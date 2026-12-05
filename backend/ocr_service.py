
from paddleocr import PaddleOCR
import pypdfium2 as pdfium
import numpy as np
import cv2
import os

from pretraitement_service import pretraiter_image


# Initialisation du moteur OCR
ocr = PaddleOCR(
    lang="fr",
    use_doc_orientation_classify=False,
    use_doc_unwarping=False,
    use_textline_orientation=False,
    engine="paddle",
    enable_mkldnn=False,
    cpu_threads=4
)


# Dossier des images prétraitées
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

DOSSIER_PRETRAITE = os.path.join(
    BASE_DIR,
    "preprocessed"
)

os.makedirs(DOSSIER_PRETRAITE, exist_ok=True)


def extraire_resultats(resultats):

    lignes = []

    for resultat in resultats:

        donnees = resultat.json

        if "res" in donnees:
            donnees = donnees["res"]

        textes = donnees.get("rec_texts", [])
        scores = donnees.get("rec_scores", [])

        for texte, score in zip(textes, scores):

            lignes.append({
                "texte": str(texte),
                "confiance": float(score)
            })

    return lignes


def enregistrer_image_pretraitee(image, nom):

    chemin = os.path.join(
        DOSSIER_PRETRAITE,
        nom
    )

    succes = cv2.imwrite(chemin, image)

    if not succes:
        raise RuntimeError(
            "Impossible d'enregistrer l'image prétraitée."
        )

    return chemin


def analyser_image(chemin):

    print("1. Chargement de l'image...", flush=True)

    image = cv2.imread(chemin)

    if image is None:
        raise ValueError(
            "Impossible de lire l'image."
        )

    print("2. Prétraitement de l'image...", flush=True)

    image_pretraitee = pretraiter_image(image)

    nom = os.path.splitext(
        os.path.basename(chemin)
    )[0]

    chemin_pretraite = enregistrer_image_pretraitee(
        image_pretraitee,
        nom + "_pretraitee.png"
    )

    print("3. Détection et reconnaissance OCR...", flush=True)

    resultats = ocr.predict(chemin_pretraite)

    lignes = extraire_resultats(resultats)

    print("4. Reconnaissance terminée !", flush=True)

    return lignes


def analyser_pdf(chemin):

    document = pdfium.PdfDocument(chemin)

    toutes_les_pages = []

    nom_document = os.path.splitext(
        os.path.basename(chemin)
    )[0]

    try:

        for numero_page in range(len(document)):

            print(
                f"Analyse de la page {numero_page + 1}...",
                flush=True
            )

            page = document[numero_page]

            try:

                image = page.render(scale=2).to_pil()
                image = image.convert("RGB")

                tableau_image = np.array(image)

                image_bgr = cv2.cvtColor(
                    tableau_image,
                    cv2.COLOR_RGB2BGR
                )

                print(
                    "Prétraitement de la page...",
                    flush=True
                )

                image_pretraitee = pretraiter_image(
                    image_bgr
                )

                nom = (
                    f"{nom_document}_page_"
                    f"{numero_page + 1}_pretraitee.png"
                )

                chemin_pretraite = enregistrer_image_pretraitee(
                    image_pretraitee,
                    nom
                )

                resultats = ocr.predict(chemin_pretraite)

                lignes = extraire_resultats(resultats)

                toutes_les_pages.append({
                    "page": numero_page + 1,
                    "lignes": lignes
                })

            finally:
                page.close()

    finally:
        document.close()

    return toutes_les_pages


def analyser_facture(chemin):

    extension = os.path.splitext(chemin)[1].lower()

    if extension == ".pdf":

        pages = analyser_pdf(chemin)

        lignes = []

        for page in pages:
            lignes.extend(page["lignes"])

    else:

        lignes = analyser_image(chemin)

        pages = [{
            "page": 1,
            "lignes": lignes
        }]

    texte_complet = "\n".join(
        ligne["texte"]
        for ligne in lignes
    )

    return {
        "texte_complet": texte_complet,
        "lignes": lignes,
        "nombre_lignes": len(lignes),
        "pages": pages
    }
