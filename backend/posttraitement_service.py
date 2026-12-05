
import re
import unicodedata


def nettoyer_texte(texte):
    if not texte:
        return ""

    # Supprimer les caractères de contrôle
    texte = "".join(
        c for c in texte
        if c.isprintable() or c in "\n\t"
    )

    # Uniformiser les espaces
    texte = re.sub(r"[ \t]+", " ", texte)

    # Supprimer les espaces inutiles autour des lignes
    lignes = [
        ligne.strip()
        for ligne in texte.splitlines()
        if ligne.strip()
    ]

    return "\n".join(lignes)


def normaliser_texte(texte):
    """Faciliter la comparaison des étiquettes."""

    texte = texte.lower().strip()

    texte = unicodedata.normalize("NFD", texte)

    texte = "".join(
        c for c in texte
        if unicodedata.category(c) != "Mn"
    )

    return texte


def nettoyer_lignes(lignes):
    resultat = []

    for ligne in lignes:
        texte = nettoyer_texte(ligne.get("texte", ""))

        if texte:
            resultat.append({
                "texte": texte,
                "confiance": float(
                    ligne.get("confiance", 0)
                )
            })

    return resultat


def verifier_confiance(lignes, seuil=0.80):
    """Retourner les lignes nécessitant une vérification."""

    incertaines = []

    for ligne in lignes:
        confiance = ligne.get("confiance", 0)

        if confiance < seuil:
            incertaines.append(ligne)

    return incertaines
