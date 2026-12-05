import re
from datetime import datetime


def convertir_montant(valeur):

    if valeur is None:
        return None

    valeur = str(valeur).strip()

    valeur = re.sub(
        r"[^0-9,.]",
        "",
        valeur.replace(" ", "")
    )

    if not valeur:
        return None

    if "," in valeur and "." in valeur:

        if valeur.rfind(",") > valeur.rfind("."):
            valeur = valeur.replace(".", "")
            valeur = valeur.replace(",", ".")
        else:
            valeur = valeur.replace(",", "")

    elif "," in valeur:
        valeur = valeur.replace(",", ".")

    try:
        return round(float(valeur), 2)

    except ValueError:
        return None


def date_valide(valeur):

    if not valeur:
        return False

    formats = [
        "%d/%m/%Y",
        "%d-%m-%Y",
        "%Y-%m-%d",
        "%Y/%m/%d",
        "%d/%m/%y",
        "%d-%m-%y"
    ]

    for format_date in formats:

        try:
            datetime.strptime(valeur, format_date)
            return True

        except ValueError:
            continue

    return False


def valider_facture(champs):

    erreurs = []
    alertes = []

    if not champs.get("numero_facture"):
        alertes.append("Numéro de facture manquant.")

    if not champs.get("date"):
        alertes.append("Date de facture manquante.")

    elif not date_valide(str(champs["date"])):
        alertes.append("Le format de la date semble incorrect.")

    if not champs.get("fournisseur"):
        alertes.append("Fournisseur non identifié.")

    ht = convertir_montant(champs.get("total_ht"))
    tva = convertir_montant(champs.get("total_tva"))
    ttc = convertir_montant(champs.get("total_ttc"))

    montants = {
        "total_ht": ht,
        "total_tva": tva,
        "total_ttc": ttc
    }

    if ht is not None and tva is not None and ttc is not None:

        if abs((ht + tva) - ttc) > 0.02:
            erreurs.append(
                "Incohérence entre le total HT, la TVA et le TTC."
            )

    else:
        alertes.append(
            "Impossible de vérifier les montants : "
            "une ou plusieurs valeurs sont manquantes."
        )

    return {
        "montants": montants,
        "valide": len(erreurs) == 0,
        "erreurs": erreurs,
        "alertes": alertes
    }