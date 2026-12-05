
import cv2
import numpy as np


# =====================================================
# 1. REDIMENSIONNEMENT
# =====================================================

def redimensionner(image, taille_max=2500):

    hauteur, largeur = image.shape[:2]
    dimension_max = max(hauteur, largeur)

    # Réduire uniquement les images trop grandes
    if dimension_max > taille_max:

        facteur = taille_max / dimension_max

        image = cv2.resize(
            image,
            None,
            fx=facteur,
            fy=facteur,
            interpolation=cv2.INTER_AREA
        )

    return image


# =====================================================
# 2. CONVERSION EN NIVEAUX DE GRIS
# =====================================================

def convertir_gris(image):

    if len(image.shape) == 2:
        return image.copy()

    return cv2.cvtColor(
        image,
        cv2.COLOR_BGR2GRAY
    )


# =====================================================
# 3. CORRECTION DE PERSPECTIVE
# =====================================================

def ordonner_points(points):

    points = np.array(points, dtype="float32")

    somme = points.sum(axis=1)
    difference = np.diff(points, axis=1)

    haut_gauche = points[np.argmin(somme)]
    bas_droite = points[np.argmax(somme)]

    haut_droite = points[np.argmin(difference)]
    bas_gauche = points[np.argmax(difference)]

    return np.array([
        haut_gauche,
        haut_droite,
        bas_droite,
        bas_gauche
    ], dtype="float32")


def corriger_perspective(image):

    hauteur, largeur = image.shape[:2]

    # Réduire temporairement l'image pour détecter le document
    facteur = min(1.0, 1000 / max(hauteur, largeur))

    petite = cv2.resize(
        image,
        None,
        fx=facteur,
        fy=facteur,
        interpolation=cv2.INTER_AREA
    )

    gris = convertir_gris(petite)

    flou = cv2.GaussianBlur(
        gris,
        (5, 5),
        0
    )

    contours = cv2.Canny(
        flou,
        50,
        150
    )

    contours = cv2.dilate(
        contours,
        np.ones((3, 3), np.uint8),
        iterations=1
    )

    contours_trouves, _ = cv2.findContours(
        contours,
        cv2.RETR_LIST,
        cv2.CHAIN_APPROX_SIMPLE
    )

    contours_trouves = sorted(
        contours_trouves,
        key=cv2.contourArea,
        reverse=True
    )

    points_document = None

    for contour in contours_trouves[:10]:

        perimetre = cv2.arcLength(
            contour,
            True
        )

        approximation = cv2.approxPolyDP(
            contour,
            0.02 * perimetre,
            True
        )

        if len(approximation) == 4:

            aire = cv2.contourArea(approximation)

            aire_image = petite.shape[0] * petite.shape[1]

            # Éviter de détecter un petit objet
            if aire > 0.20 * aire_image:

                points_document = approximation.reshape(4, 2)
                break

    # Si les quatre coins ne sont pas détectés,
    # conserver l'image originale
    if points_document is None:
        return image

    # Revenir aux dimensions de l'image originale
    points_document = points_document / facteur

    points = ordonner_points(points_document)

    haut_gauche, haut_droite, bas_droite, bas_gauche = points

    largeur_1 = np.linalg.norm(
        bas_droite - bas_gauche
    )

    largeur_2 = np.linalg.norm(
        haut_droite - haut_gauche
    )

    hauteur_1 = np.linalg.norm(
        haut_droite - bas_droite
    )

    hauteur_2 = np.linalg.norm(
        haut_gauche - bas_gauche
    )

    nouvelle_largeur = int(max(largeur_1, largeur_2))
    nouvelle_hauteur = int(max(hauteur_1, hauteur_2))

    if nouvelle_largeur < 100 or nouvelle_hauteur < 100:
        return image

    destination = np.array([
        [0, 0],
        [nouvelle_largeur - 1, 0],
        [nouvelle_largeur - 1, nouvelle_hauteur - 1],
        [0, nouvelle_hauteur - 1]
    ], dtype="float32")

    matrice = cv2.getPerspectiveTransform(
        points,
        destination
    )

    resultat = cv2.warpPerspective(
        image,
        matrice,
        (nouvelle_largeur, nouvelle_hauteur),
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=(255, 255, 255)
    )

    return resultat


# =====================================================
# 4. CORRECTION DES PETITES INCLINAISONS
# =====================================================

def corriger_inclinaison(image):

    hauteur, largeur = image.shape[:2]

    gris = convertir_gris(image)

    seuil = cv2.threshold(
        gris,
        0,
        255,
        cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU
    )[1]

    lignes = cv2.HoughLinesP(
        seuil,
        1,
        np.pi / 180,
        threshold=100,
        minLineLength=max(50, largeur // 5),
        maxLineGap=15
    )

    if lignes is None:
        return image

    angles = []

    for ligne in lignes:

        x1, y1, x2, y2 = ligne[0]

        angle = np.degrees(
            np.arctan2(y2 - y1, x2 - x1)
        )

        if -7 <= angle <= 7:
            angles.append(angle)

    if not angles:
        return image

    angle_median = float(np.median(angles))

    # Éviter les rotations inutiles ou incorrectes
    if abs(angle_median) < 0.5 or abs(angle_median) > 5:
        return image

    centre = (largeur // 2, hauteur // 2)

    matrice = cv2.getRotationMatrix2D(
        centre,
        angle_median,
        1.0
    )

    resultat = cv2.warpAffine(
        image,
        matrice,
        (largeur, hauteur),
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=255
    )

    return resultat


# =====================================================
# 5. CORRECTION LEGERE DE L'ECLAIRAGE
# =====================================================

def corriger_eclairage(image):

    gris = convertir_gris(image)

    fond = cv2.GaussianBlur(
        gris,
        (0, 0),
        sigmaX=25,
        sigmaY=25
    )

    # Éviter les divisions par zéro
    fond = np.maximum(fond, 30).astype(np.uint8)

    corrigee = cv2.divide(
        gris,
        fond,
        scale=220
    )

    return corrigee


# =====================================================
# 6. REDUCTION DU BRUIT
# =====================================================

def reduire_bruit(image):

    return cv2.fastNlMeansDenoising(
        image,
        None,
        h=5,
        templateWindowSize=7,
        searchWindowSize=21
    )


# =====================================================
# 7. AMELIORATION DU CONTRASTE
# =====================================================

def ameliorer_contraste(image):

    clahe = cv2.createCLAHE(
        clipLimit=1.5,
        tileGridSize=(8, 8)
    )

    return clahe.apply(image)


# =====================================================
# 8. AMELIORATION LEGERE DE LA NETTETE
# =====================================================

def ameliorer_nettete(image):

    flou = cv2.GaussianBlur(
        image,
        (0, 0),
        1.0
    )

    resultat = cv2.addWeighted(
        image,
        1.2,
        flou,
        -0.2,
        0
    )

    return resultat


# =====================================================
# 9. BINARISATION
# =====================================================

def binarisation_adaptative(image):

    return cv2.adaptiveThreshold(
        image,
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        31,
        10
    )


# =====================================================
# 10. PIPELINE COMPLET DE PRETRAITEMENT
# =====================================================

def pretraiter_image(image, utiliser_binarisation=False):

    if image is None:
        raise ValueError("Image invalide.")

    # 1. Redimensionnement
    image = redimensionner(image)

    # 2. Correction de perspective
    image = corriger_perspective(image)

    # 3. Conversion en niveaux de gris
    gris = convertir_gris(image)

    # 4. Correction de l'inclinaison
    gris = corriger_inclinaison(gris)

    # 5. Correction de l'éclairage
    gris = corriger_eclairage(gris)

    # 6. Réduction du bruit
    gris = reduire_bruit(gris)

    # 7. Amélioration du contraste
    gris = ameliorer_contraste(gris)

    # 8. Amélioration de la netteté
    gris = ameliorer_nettete(gris)

    # 9. Binarisation facultative
    if utiliser_binarisation:
        gris = binarisation_adaptative(gris)

    # Retourner une image à trois canaux pour PaddleOCR
    resultat = cv2.cvtColor(
        gris,
        cv2.COLOR_GRAY2BGR
    )

    return resultat
