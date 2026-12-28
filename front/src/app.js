// Interface de BiblioKube. Tous les appels passent par la même adresse (/api/...) :
// nginx les redirige vers le bon microservice (voir nginx.conf).

const STATUSES = { a_lire: "À lire", en_cours: "En cours", lu: "Lus" };
// Couleurs de reliure : [fond, texte]
const CLOTHS = [
  ["#1f5b4a", "#fff"], ["#9c2f36", "#fff"], ["#d9a02e", "#16262f"],
  ["#24508a", "#fff"], ["#6a3d5e", "#fff"], ["#8fb3ad", "#16262f"],
];

const $ = (selector) => document.querySelector(selector);

// sessionStorage : la connexion survit au rechargement, pas à la fermeture de l'onglet.
let token = sessionStorage.getItem("token");
let username = sessionStorage.getItem("username");
let entries = [];      // livres de l'utilisateur connecté
let suggestions = [];  // classiques proposés à l'accueil
let results = [];      // livres affichés sous la recherche
let pendingBook = null; // livre à ajouter dès que l'utilisateur est connecté

// ---------- Appels aux microservices ----------

async function api(path, options = {}) {
  const headers = { ...options.headers };
  if (token) headers.Authorization = `Bearer ${token}`;
  if (options.json) {
    headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(options.json);
  }
  const response = await fetch(`/api${path}`, { ...options, headers });
  if (response.status === 204) return null; // suppression réussie, réponse vide

  // En cas de panne, nginx renvoie une page HTML et non du JSON.
  const body = await response.json().catch(() => ({}));
  if (response.ok) return body;

  if (response.status === 401 && token) logout(); // jeton expiré
  // Une erreur de validation FastAPI (422) contient une liste, pas un texte.
  const readable = typeof body.detail === "string";
  throw new Error(readable ? body.detail : "Le service ne répond pas. Réessaie dans un instant.");
}

// ---------- Construction de la page ----------

// textContent (et jamais innerHTML) : un titre contenant du HTML reste du texte.
function element(tag, text = "", className = "") {
  const node = document.createElement(tag);
  node.textContent = text;
  node.className = className;
  return node;
}

function button(text, onClick, className = "") {
  const node = element("button", text, className);
  node.type = "button";
  node.addEventListener("click", onClick);
  return node;
}

// Nombre calculé à partir du titre : un livre garde toujours la même couleur.
function hash(text) {
  return [...text].reduce((sum, letter) => (sum * 43 + letter.codePointAt(0)) % 9973, 7);
}

function dress(node, book) {
  const [background, color] = CLOTHS[hash(book.title) % CLOTHS.length];
  node.style.background = background;
  node.style.color = color;
  return node;
}

function spine(book) {
  const node = dress(button(book.title, () => openBook(book), "spine"), book);
  node.style.height = `${72 + (hash(book.title) % 25)}%`;
  node.title = `${book.title}, ${book.author}`;
  return node;
}

function cover(book) {
  const cloth = dress(element("div", book.title, "cover"), book);
  if (!book.cover_id) return cloth;
  const image = element("img", "", "cover");
  image.alt = "";
  image.loading = "lazy";
  image.src = `https://covers.openlibrary.org/b/id/${Number(book.cover_id)}-M.jpg`;
  image.addEventListener("error", () => image.replaceWith(cloth));
  return image;
}

function shelf(title, books, emptyText) {
  const node = element("div", "", "shelf");
  const row = element("div", "", "spines");
  row.append(...(books.length ? books.map(spine) : [element("p", emptyText)]));
  node.append(row, element("h2", title));
  return node;
}

function render() {
  $("#account").replaceChildren(
    ...(token
      ? [element("span", username), button("Se déconnecter", logout, "quiet")]
      : [button("Se connecter", () => openLogin())]),
  );

  $("#shelves").replaceChildren(
    ...(token
      ? Object.entries(STATUSES).map(([status, label]) =>
          shelf(label, entries.filter((entry) => entry.status === status), "Aucun livre ici."))
      : [shelf("Quelques classiques pour commencer", suggestions, "Chargement…")]),
  );

  $("#results").replaceChildren(
    ...results.map((book) => {
      const item = element("li");
      const owned = entries.some((entry) => entry.key === book.key);
      const add = button(owned ? "Dans ta liste" : "Ajouter", () => addBook(book));
      add.disabled = owned;
      add.classList.toggle("quiet", owned);
      item.append(
        cover(book),
        element("h3", book.title),
        element("p", [book.author, book.year].filter(Boolean).join(", ")),
        add,
      );
      return item;
    }),
  );
}

// ---------- Fiche d'un livre ----------

function openBook(book) {
  $("#book-title").textContent = book.title;
  $("#book-details").textContent = [book.author, book.year].filter(Boolean).join(", ");
  $("#book .error").textContent = "";

  const actions = book.id // seuls les livres de la liste ont un id
    ? [
        ...Object.entries(STATUSES).map(([status, label]) => {
          const choice = button(label, () => changeEntry(book, "PATCH", { status }));
          choice.setAttribute("aria-pressed", book.status === status);
          return choice;
        }),
        button("Retirer de ma liste", () => changeEntry(book, "DELETE"), "quiet"),
      ]
    : [button("Ajouter à ma liste", () => addBook(book))];
  $("#book-actions").replaceChildren(...actions);
  $("#book").showModal();
}

async function changeEntry(book, method, json) {
  try {
    await api(`/reading/entries/${book.id}`, { method, json });
    await loadEntries();
    $("#book").close();
  } catch (error) {
    $("#book .error").textContent = error.message;
  }
}

async function addBook(book) {
  $("#book").close();
  if (!token) {
    pendingBook = book;
    openLogin("Connecte-toi pour ajouter ce livre à ta liste.");
    return;
  }
  try {
    await api("/reading/entries", { method: "POST", json: book });
    await loadEntries();
    $("#message").textContent = `« ${book.title} » est dans ta liste.`;
  } catch (error) {
    $("#message").textContent = error.message;
  }
}

async function loadEntries() {
  entries = token ? await api("/reading/entries") : [];
  render();
}

// ---------- Compte ----------

function openLogin(message = "") {
  $("#login .error").textContent = message;
  $("#login").showModal();
}

function logout() {
  sessionStorage.clear();
  token = username = null;
  entries = [];
  render();
}

$("#login-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = new FormData(event.target);
  try {
    if (event.submitter?.value === "register") {
      await api("/auth/register", { method: "POST", json: Object.fromEntries(form) });
    }
    // /login attend un formulaire (norme OAuth2), d'où URLSearchParams.
    const session = await api("/auth/login", { method: "POST", body: new URLSearchParams(form) });
    token = session.access_token;
    username = form.get("username").toLowerCase();
    sessionStorage.setItem("token", token);
    sessionStorage.setItem("username", username);
    event.target.reset();
    $("#login").close();
    await loadEntries();
    const book = pendingBook;
    pendingBook = null;
    if (book) await addBook(book);
  } catch (error) {
    $("#login .error").textContent = error.message;
  }
});

$("#login").addEventListener("close", () => { if (!token) pendingBook = null; });

// ---------- Recherche ----------

$("#search").addEventListener("submit", async (event) => {
  event.preventDefault();
  const query = $("#q").value.trim();
  $("#message").textContent = "Recherche en cours…";
  try {
    results = await api(`/catalog/search?q=${encodeURIComponent(query)}`);
    $("#results-title").textContent = results.length ? `Résultats pour « ${query} »` : "";
    $("#message").textContent = results.length ? "" : "Aucun livre trouvé. Essaie un autre titre.";
    render();
  } catch (error) {
    $("#message").textContent = error.message;
  }
});

// ---------- Démarrage ----------

async function start() {
  render();
  try {
    suggestions = results = await api("/catalog/suggestions");
    $("#results-title").textContent = "À découvrir";
    await loadEntries();
  } catch (error) {
    $("#message").textContent = error.message;
  }
}

start();
