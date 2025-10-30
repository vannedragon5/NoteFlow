from PyQt5.QtWidgets import (
    QApplication, QWidget, QLabel, QVBoxLayout, QCheckBox, QPushButton,
    QComboBox, QMessageBox, QProgressBar, QScrollArea, QFrame
)
import os
from gen_bulletins import globale_fonction
from utils import resource_path


def resource_path(relative_path):
    """ Get absolute path to resource, works for dev and for PyInstaller """
    try:
        # PyInstaller creates a temp folder and stores path in _MEIPASS
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")

    return os.path.join(base_path, relative_path)


# Emplacement fixe des dossiers
CHEMIN_SECTIONS = resource_path("Resource/.my_app_data")

class BulletinGenerator(QWidget):
    def __init__(self):
        super().__init__()

        self.setWindowTitle("Génération des Bulletins")
        self.setGeometry(100, 100, 350, 500)

        layout = QVBoxLayout(self)

        # Label pour le semestre
        self.label_semestre = QLabel("Sélectionner le semestre :")
        layout.addWidget(self.label_semestre)

        # Menu déroulant pour les semestres
        self.semestre_selectionne = QComboBox()
        self.semestre_selectionne.addItems(["1er semestre", "2ème semestre", "3ème semestre"])
        layout.addWidget(self.semestre_selectionne)

        # ScrollArea pour les cases à cocher (dossiers)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        layout.addWidget(self.scroll)

        self.frame = QFrame()
        self.scroll.setWidget(self.frame)
        self.checkboxes_layout = QVBoxLayout(self.frame)

        # Charger les dossiers en cases à cocher
        self.cases = {}
        self.charger_sections()

        # Bouton de génération
        self.btn_generer = QPushButton("Générer les Bulletins")
        self.btn_generer.clicked.connect(self.generer_bulletins)
        layout.addWidget(self.btn_generer)

        # Barre de progression
        self.progress_bar = QProgressBar()
        layout.addWidget(self.progress_bar)

    def charger_sections(self):
        """Charge les dossiers sous forme de cases à cocher."""
        if not os.path.exists(CHEMIN_SECTIONS):
            QMessageBox.critical(self, "Erreur", f"Le dossier {CHEMIN_SECTIONS} n'existe pas.")
            return

        dossiers = [d for d in os.listdir(CHEMIN_SECTIONS) if os.path.isdir(os.path.join(CHEMIN_SECTIONS, d))]
        if not dossiers:
            QMessageBox.warning(self, "Attention", "Aucun dossier trouvé dans 'sections'.")
            return

        for dossier in dossiers:
            checkbox = QCheckBox(dossier)
            self.cases[dossier] = checkbox
            self.checkboxes_layout.addWidget(checkbox)

    def generer_bulletins(self):
        """Lance le traitement pour les dossiers cochés."""
        selectionnes = [dossier for dossier, cb in self.cases.items() if cb.isChecked()]
        semestre = self.semestre_selectionne.currentText()

        if not selectionnes:
            QMessageBox.warning(self, "Attention", "Veuillez sélectionner au moins un dossier.")
            return

        if not semestre:
            QMessageBox.warning(self, "Attention", "Veuillez sélectionner un semestre.")
            return

        try:
            for index, dossier in enumerate(selectionnes):
                chemin_complet = os.path.join(CHEMIN_SECTIONS, dossier)
                print(f"Traitement en cours pour : {chemin_complet}")
                self.progress_bar.setValue(int((index + 1) / len(selectionnes) * 100))
                QApplication.processEvents()  # Rafraîchir l'interface
                globale_fonction(chemin_complet, semestre)

            QMessageBox.information(self, "Succès", "Les bulletins ont été générés avec succès !")
            self.progress_bar.setValue(100)
        except Exception as e:
            QMessageBox.critical(self, "Erreur", f"Une erreur est survenue : {e}")
            self.progress_bar.setValue(0)

if __name__ == "__main__":
    import sys
    app = QApplication(sys.argv)
    window = BulletinGenerator()
    window.show()
    sys.exit(app.exec_())




