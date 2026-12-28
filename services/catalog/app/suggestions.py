"""Sélection de classiques français proposée à l'accueil."""


def classique(key: str, title: str, author: str, year: int) -> dict:
    return {
        "key": f"classique/{key}",
        "title": title,
        "author": author,
        "year": year,
        "cover_id": None,
    }


SUGGESTIONS = [
    classique("les-miserables", "Les Misérables", "Victor Hugo", 1862),
    classique("bel-ami", "Bel-Ami", "Guy de Maupassant", 1885),
    classique("candide", "Candide", "Voltaire", 1759),
    classique("germinal", "Germinal", "Émile Zola", 1885),
    classique("madame-bovary", "Madame Bovary", "Gustave Flaubert", 1857),
    classique("le-pere-goriot", "Le Père Goriot", "Honoré de Balzac", 1835),
    classique("le-rouge-et-le-noir", "Le Rouge et le Noir", "Stendhal", 1830),
    classique("les-trois-mousquetaires", "Les Trois Mousquetaires", "Alexandre Dumas", 1844),
]
