import re
import unicodedata


# ==================================================
# 1. NORMALISATION
# ==================================================

def normaliser(texte):
    texte = str(texte).lower().strip()

    texte = unicodedata.normalize("NFD", texte)

    texte = "".join(
        caractere
        for caractere in texte
        if unicodedata.category(caractere) != "Mn"
    )

    texte = texte.replace("°", " ")
    texte = texte.replace("º", " ")

    texte = re.sub(r"[^a-z0-9\s]", " ", texte)
    texte = re.sub(r"\s+", " ", texte)

    return texte.strip()


# ==================================================
# 2. LIBELLES
# ==================================================

ETIQUETTES = {
    "date": [
        "date facture",
        "date de facture",
        "date",
        "invoice date"
    ],

    "client": [
        "nom du client",
        "client",
        "bill to"
    ],

    "fournisseur": [
        "fournisseur",
        "nom fournisseur",
        "supplier"
    ],

    "total_ht": [
        "total ht",
        "montant ht",
        "total hors taxe",
        "subtotal"
    ],

    "total_tva": [
        "total tva",
        "montant tva",
        "tva",
        "vat amount"
    ],

    "total_ttc": [
        "total ttc",
        "net a payer",
        "total a payer",
        "grand total"
    ]
}


# ==================================================
# 3. RECONNAISSANCE DES LIBELLES
# ==================================================

def ligne_correspond_au_libelle(ligne, etiquettes):

    texte = normaliser(ligne)

    for etiquette in etiquettes:

        etiquette_norm = normaliser(etiquette)

        if texte == etiquette_norm:
            return True

        if texte.startswith(etiquette_norm + " "):
            return True

    return False


# ==================================================
# 4. EXTRACTION DU NUMERO DE FACTURE
# ==================================================

def extraire_numero_facture(lignes):

    motif = re.compile(
        r"^\s*(?:"
        r"num[eé]ro\s*(?:de\s*)?facture|"
        r"n\s*[°ºo.]?\s*(?:de\s*)?facture|"
        r"no\s*facture|"
        r"facture\s*(?:num[eé]ro|n\s*[°ºo.]?)|"
        r"invoice\s*(?:number|no)"
        r")\s*[:#\-]?\s*(.*?)\s*$",
        re.IGNORECASE
    )

    for index, ligne in enumerate(lignes):

        correspondance = motif.match(ligne)

        if not correspondance:
            continue

        valeur = correspondance.group(1).strip()

        # Numéro présent sur la même ligne
        if valeur:

            resultat = re.match(
                r"^([A-Z0-9][A-Z0-9/_-]*)",
                valeur,
                re.IGNORECASE
            )

            if resultat:
                return resultat.group(1)

        # Numéro sur la ligne suivante
        if index + 1 < len(lignes):

            suivante = lignes[index + 1].strip()

            # Ne prendre qu'une valeur isolée,
            # jamais une adresse ou une date.
            resultat = re.fullmatch(
                r"([A-Z0-9][A-Z0-9/_-]*)",
                suivante,
                re.IGNORECASE
            )

            if resultat:
                return resultat.group(1)

    return None


# ==================================================
# 5. EXTRACTION DE LA DATE
# ==================================================

MOTIF_DATE = re.compile(
    r"(?<!\d)"
    r"(?:"
    r"\d{1,2}[/-]\d{1,2}[/-]\d{2,4}"
    r"|"
    r"\d{4}[/-]\d{1,2}[/-]\d{1,2}"
    r")"
    r"(?!\d)"
)


def extraire_date(lignes):

    for index, ligne in enumerate(lignes):

        if ligne_correspond_au_libelle(
            ligne,
            ETIQUETTES["date"]
        ):

            resultat = MOTIF_DATE.search(ligne)

            if resultat:
                return resultat.group(0)

            for suivante in lignes[index + 1:index + 3]:

                resultat = MOTIF_DATE.search(suivante)

                if resultat:
                    return resultat.group(0)

    return None


# ==================================================
# 6. EXTRACTION DU CLIENT
# ==================================================

def extraire_client(lignes):

    motif = re.compile(
        r"^\s*(?:nom\s+du\s+client|client|bill\s+to)\s*[:#\-]?\s*(.*)$",
        re.IGNORECASE
    )

    for index, ligne in enumerate(lignes):

        resultat = motif.match(ligne)

        if not resultat:
            continue

        valeur = resultat.group(1).strip()

        if valeur:
            return valeur

        if index + 1 < len(lignes):

            suivante = lignes[index + 1].strip()

            if suivante and not ligne_correspond_au_libelle(
                suivante,
                [
                    "adresse",
                    "date",
                    "numero facture",
                    "fournisseur"
                ]
            ):
                return suivante

    return None


# ==================================================
# 7. EXTRACTION DU FOURNISSEUR
# ==================================================

def extraire_fournisseur(lignes):

    motif = re.compile(
        r"^\s*(?:fournisseur|nom\s+fournisseur|supplier)\s*[:#\-]?\s*(.*)$",
        re.IGNORECASE
    )

    for index, ligne in enumerate(lignes):

        resultat = motif.match(ligne)

        if not resultat:
            continue

        valeur = resultat.group(1).strip()

        if valeur:
            return valeur

        if index + 1 < len(lignes):
            return lignes[index + 1].strip()

    # À défaut, prendre le premier texte avant FACTURE
    for ligne in lignes:

        texte = normaliser(ligne)

        if texte in ["facture", "invoice"]:
            break

        if not texte:
            continue

        if re.search(
            r"\b(adresse|avenue|rue|boulevard|route|street|road)\b",
            texte
        ):
            continue

        if re.search(r"\b\d{4,}\b", texte):
            continue

        return ligne.strip()

    return None


# ==================================================
# 8. EXTRACTION DES MONTANTS
# ==================================================

MOTIF_MONTANT = re.compile(
    r"(?<![\w/])"
    r"(\d+(?:[ .]\d{3})*(?:[,.]\d{2})?)"
    r"\s*(€|EUR|DT|TND)?"
    r"(?!\s*%)"
    r"(?!\w)",
    re.IGNORECASE
)


def trouver_montant(texte):

    resultat = MOTIF_MONTANT.search(texte)

    if resultat:

        montant = resultat.group(1).strip()
        devise = resultat.group(2) or ""

        return (montant + " " + devise).strip()

    return None


def extraire_montant_par_libelle(lignes, etiquettes):

    for index, ligne in enumerate(lignes):

        if not ligne_correspond_au_libelle(
            ligne,
            etiquettes
        ):
            continue

        montant = trouver_montant(ligne)

        if montant:
            return montant

        if index + 1 < len(lignes):

            suivante = lignes[index + 1].strip()

            montant = trouver_montant(suivante)

            if montant:
                return montant

    return None


# ==================================================
# 9. EXTRACTION COMPLETE
# ==================================================

def extraire_champs(texte):

    lignes = [
        ligne.strip()
        for ligne in texte.splitlines()
        if ligne.strip()
    ]

    champs = {
        "numero_facture": extraire_numero_facture(lignes),

        "fournisseur": extraire_fournisseur(lignes),

        "date": extraire_date(lignes),

        "client": extraire_client(lignes),

        "total_ht": extraire_montant_par_libelle(
            lignes,
            ETIQUETTES["total_ht"]
        ),

        "total_tva": extraire_montant_par_libelle(
            lignes,
            ETIQUETTES["total_tva"]
        ),

        "total_ttc": extraire_montant_par_libelle(
            lignes,
            ETIQUETTES["total_ttc"]
        )
    }

    return champs