from django.db import models
from django.contrib.auth.models import User
import uuid
from decimal import Decimal  # Ajout crucial pour la sécurité des calculs financiers
from django.utils import timezone 
from django.db.models import Sum
from django.core.exceptions import ValidationError
from django.core.exceptions import ObjectDoesNotExist
from django.conf import settings 
from django.db import transaction
from django.core.exceptions import ObjectDoesNotExist




# 1. CONFIGURATION ET BASE =============================================

class ConfigurationHopital(models.Model):
    taux_usd_en_cdf = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('2500.00'))
    derniere_mise_a_jour = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Configuration du Taux"

    # AJOUTEZ CE BLOC ICI
    @classmethod
    def get_taux(cls):
        """Récupère le taux actuel ou renvoie 2500 par défaut si aucune config n'existe."""
        config = cls.objects.first()
        if config:
            return config.taux_usd_en_cdf
        return Decimal('2500.00')

    def __str__(self):
        return f"1 USD = {self.taux_usd_en_cdf} CDF"

# 2. ROLE =======================================================
class Role(models.Model):
    roleName = models.CharField(max_length=30)
 
    def __str__(self):
        return self.roleName

# 3. FONCTION ======================================================
class Fonction(models.Model):
    fonctionKey = models.ForeignKey(Role, on_delete=models.SET_NULL, null=True)
    userKey = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='user_fonction')
    autorisation = models.CharField(max_length=30, default='oui')

    def __str__(self):
        if self.userKey and self.fonctionKey:
            return f"{self.userKey.username} - {self.fonctionKey.roleName}"
        return f"Autorisation: {self.autorisation}"

# 4. PRESTATIONS ===================================================
class Prestation(models.Model):

    CATEGORIES = [
        ('ADM', 'Administratif'),
        ('CONS', 'Consultation'),
        ('LABO', 'Laboratoire'),
        ('SOIN', 'Soins'),
        ('ECHO', 'Échographie'),
        ('RADIO', 'Radiologie'),
        ('SCAN', 'Scanner'),
        ('IRM', 'IRM'),
        ('CARDIO', 'Cardiographie'),
        ('GYNECO', 'Gynécographie'),
        ('ONCO', 'Oncologie'),
        ('ORTHO', 'Orthopédie'),
        ('DERMA', 'Dermatologie'),
        ('OPHTA', 'Ophtalmologie'),
        ('PSY', 'Psychiatrie'),
        ('KINE', 'Rééducation / Kinésithérapie'),
        ('MED', 'Acte Médical'),
        ('CHIR', 'Acte Chirurgical'),
        ('CONS_MAT', 'Consultation Maternité'),
        ('MAT', 'Forfait Maternité / Accouchement'),
        ('DIALYSE', 'Dialyse'), 

        # Nouvelle catégorie
        ('CAMP', 'Campagne médicale'),
    ]

    libelle = models.CharField(
        max_length=200,
        verbose_name='Libellé'
    )

    code = models.CharField(
        max_length=50,
        blank=True,
        null=True,
        unique=True,
        verbose_name="Code de l'acte",
        help_text=(
            "Code interne ou nomenclature "
            "(exemple : HD4H, DPJ, etc.)"
        )
    )

    categorie = models.CharField(
        max_length=10,
        choices=CATEGORIES,
        verbose_name='Catégorie'
    )

    prix = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('0.00'),
        verbose_name='Prix'
    )

    # Pour l'instant, le prix est considéré en USD.
    # La devise réelle du paiement sera gérée dans Paiement.
    devise = models.CharField(
        max_length=3,
        choices=[
            ('USD', 'USD'),
            ('CDF', 'CDF'),
        ],
        default='USD',
        verbose_name='Devise du prix'
    )

    # ==========================================================
    # INFORMATIONS DE LABORATOIRE
    # ==========================================================

    valeur_normale = models.CharField(
        max_length=150,
        blank=True,
        null=True,
        verbose_name='Valeur normale / Référence',
        help_text=(
            'Utilisée principalement pour les prestations '
            'de laboratoire. Exemple : 70-110 mg/dl.'
        )
    )

    # ==========================================================
    # DURÉE DE LA PRESTATION
    # ==========================================================

    duree_typique_minutes = models.PositiveIntegerField(
        null=True,
        blank=True,
        verbose_name='Durée typique en minutes',
        help_text=(
            'Durée habituelle de la prestation, notamment '
            'pour la dialyse.'
        )
    )

    # ==========================================================
    # PARAMÈTRES DE DIALYSE
    # ==========================================================

    debit_sang_reference_ml_min = models.PositiveIntegerField(
        null=True,
        blank=True,
        verbose_name=(
            'Débit sanguin de référence en ml/min'
        )
    )

    debit_dialysat_reference_ml_min = models.PositiveIntegerField(
        null=True,
        blank=True,
        verbose_name=(
            'Débit dialysat de référence en ml/min'
        )
    )

    # ==========================================================
    # ÉTAT DE LA PRESTATION
    # ==========================================================

    actif = models.BooleanField(
        default=True,
        verbose_name='Prestation active',
        help_text=(
            "Si décoché, la prestation n'apparaîtra plus "
            "dans les listes de sélection."
        )
    )

    # ==========================================================
    # VALIDATION
    # ==========================================================

    def clean(self):
        """
        Nettoyage et validation des données.
        """

        # Les valeurs normales sont réservées au laboratoire
        if self.categorie != 'LABO':
            self.valeur_normale = None

        # Les paramètres spécifiques sont réservés à la dialyse
        if self.categorie != 'DIALYSE':
            self.duree_typique_minutes = None
            self.debit_sang_reference_ml_min = None
            self.debit_dialysat_reference_ml_min = None

        # Le prix ne peut pas être négatif
        if self.prix < Decimal('0.00'):
            raise ValidationError({
                'prix': 'Le prix ne peut pas être négatif.'
            })

        # Le code, s'il existe, doit être propre
        if self.code:
            self.code = self.code.strip().upper()

    # ==========================================================
    # AFFICHAGE
    # ==========================================================

    def __str__(self):
        return (
            f'{self.libelle} - '
            f'{self.get_categorie_display()} - '
            f'{self.prix} {self.devise}'
        )

    class Meta:
        verbose_name = 'Prestation'
        verbose_name_plural = 'Prestations'
        ordering = [
            'categorie',
            'libelle'
        ]

# 5. SERVICE =======================================================
class Service(models.Model):
    nom = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True, null=True)
    date_creation = models.DateTimeField(default=timezone.now)

    def __str__(self):
        return self.nom

    class Meta:
        verbose_name = "Service"
        verbose_name_plural = "Services"

# 
# ======================================================== MISE EN JOUR DE CAMPAGNE 
class Campagne(models.Model):

    DEVISE_CHOICES = [
        ('USD', 'USD'),
        ('CDF', 'CDF'),
    ]

    nom = models.CharField(
        max_length=150,
        verbose_name='Nom de la campagne'
    )

    # Ancienne relation conservée temporairement
    #
    # Elle permet de garder les anciennes campagnes
    # qui possédaient une seule prestation.
    #
    # Elle pourra être supprimée plus tard après migration
    # des anciennes données.
    prestation = models.ForeignKey(
        'Prestation',
        on_delete=models.PROTECT,
        related_name='anciennes_campagnes',
        null=True,
        blank=True,
        verbose_name='Ancienne prestation'
    )

    # Nouvelle relation :
    # une campagne peut contenir plusieurs prestations
    # ou plusieurs examens.
    prestations = models.ManyToManyField(
        'Prestation',
        through='CampagnePrestation',
        related_name='campagnes',
        blank=True,
        verbose_name='Examens et prestations inclus'
    )

    # Prix global de la campagne
    #
    # Exemple :
    # Examen urine + VIH + glycémie = 300 USD
    #
    # Le patient seul paie 300 USD.
    # Le couple paie également 300 USD au total.
    prix_unitaire = models.DecimalField(
        max_digits=15,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name='Prix forfaitaire de la campagne'
    )

    devise = models.CharField(
        max_length=3,
        choices=DEVISE_CHOICES,
        default='USD',
        verbose_name='Devise'
    )

    date_debut = models.DateField(
        verbose_name='Date de début'
    )

    date_fin = models.DateField(
        null=True,
        blank=True,
        verbose_name='Date de fin'
    )

    active = models.BooleanField(
        default=True,
        verbose_name='Campagne active'
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='campagnes_creees',
        verbose_name='Créée par'
    )

    date_creation = models.DateTimeField(
        auto_now_add=True,
        null=True,
        blank=True,
        verbose_name='Date de création'
    )

    date_modification = models.DateTimeField(
        auto_now=True,
        null=True,
        blank=True,
        verbose_name='Date de modification'
    )

    def clean(self):
        """
        Validation des informations de la campagne.
        """

        if (
            self.date_debut
            and self.date_fin
            and self.date_fin < self.date_debut
        ):
            raise ValidationError({
                'date_fin': (
                    'La date de fin doit être supérieure '
                    'ou égale à la date de début.'
                )
            })

        if (
            self.prix_unitaire is not None
            and self.prix_unitaire < Decimal('0.00')
        ):
            raise ValidationError({
                'prix_unitaire': (
                    'Le prix de la campagne ne peut pas être négatif.'
                )
            })

    def save(self, *args, **kwargs):
        """
        Enregistre la campagne.

        Pour les anciennes campagnes, le prix est copié
        depuis l'ancienne prestation.

        Pour les nouvelles campagnes avec plusieurs prestations,
        le prix doit être saisi comme un forfait global.
        """

        # Compatibilité avec l'ancien fonctionnement
        if (
            self.prix_unitaire is None
            and self.prestation_id
        ):
            self.prix_unitaire = self.prestation.prix

        super().save(*args, **kwargs)

    @property
    def prix_forfait(self):
        """
        Prix global de la campagne.

        Ce montant ne dépend pas du nombre de patients.
        """

        return self.prix_unitaire or Decimal('0.00')

    @property
    def prix_inscription(self):
        """
        Prix total payé pour l'inscription.
        """

        return self.prix_forfait

    @property
    def prix_couple(self):
        """
        Ancien nom conservé pour les anciens templates.

        Le montant ne doit pas être multiplié par deux.
        """

        return self.prix_forfait

    @property
    def nombre_prestations(self):
        """
        Nombre d'examens ou prestations inclus
        dans la campagne.
        """

        return self.prestations.count()

    def prestations_incluses(self):
        """
        Retourne les prestations incluses dans la campagne
        dans l'ordre défini.
        """

        return (
            self.campagne_prestations
            .select_related('prestation')
            .order_by('ordre', 'prestation__libelle')
        )

    def est_en_cours(self):
        """
        Vérifie si la campagne est active et dans sa période.
        """

        aujourd_hui = timezone.localtime()

        if not self.active:
            return False

        if self.date_debut and aujourd_hui < self.date_debut:
            return False

        if self.date_fin and aujourd_hui > self.date_fin:
            return False

        return True

    def __str__(self):
        return self.nom

    class Meta:
        verbose_name = 'Campagne'
        verbose_name_plural = 'Campagnes'
        ordering = [
            '-date_debut',
            '-date_creation'
        ]

#===================================================================================================
# 
class CampagnePrestation(models.Model):

    campagne = models.ForeignKey(
        'Campagne',
        on_delete=models.CASCADE,
        related_name='campagne_prestations',
        verbose_name='Campagne'
    )

    prestation = models.ForeignKey(
        'Prestation',
        on_delete=models.PROTECT,
        related_name='prestations_campagnes',
        verbose_name='Examen ou prestation'
    )

    prix_reference = models.DecimalField(
        max_digits=15,
        decimal_places=2,
        default=Decimal('0.00'),
        verbose_name='Prix de référence'
    )

    ordre = models.PositiveIntegerField(
        default=1,
        verbose_name="Ordre d'affichage"
    )

    obligatoire = models.BooleanField(
        default=True,
        verbose_name='Examen obligatoire'
    )

    actif = models.BooleanField(
        default=True,
        verbose_name='Examen actif dans la campagne'
    )

    date_ajout = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Date d'ajout"
    )

    def save(self, *args, **kwargs):

        if (
            self.prix_reference == Decimal('0.00')
            and self.prestation_id
        ):
            self.prix_reference = (
                self.prestation.prix or Decimal('0.00')
            )

        super().save(*args, **kwargs)

    def __str__(self):
        return (
            f'{self.campagne.nom} - '
            f'{self.prestation.libelle}'
        )

    class Meta:
        verbose_name = 'Prestation de campagne'
        verbose_name_plural = 'Prestations de campagne'

        ordering = [
            'ordre',
            'prestation__libelle'
        ]

        constraints = [
            models.UniqueConstraint(
                fields=[
                    'campagne',
                    'prestation'
                ],
                name='unique_prestation_par_campagne'
            )
        ]        
        
# COUPLE 
class Couple(models.Model):
    campagne = models.ForeignKey(
        'Campagne',
        on_delete=models.PROTECT,
        related_name='couples'
    )

    created_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='couples_crees'
    )

    date_creation = models.DateTimeField(
        auto_now_add=True
    )

    def nombre_patients(self):
        return self.patients.count()

    def est_complet(self):
        return self.patients.count() == 2

    def __str__(self):
        return (
            f"Couple #{self.id} - "
            f"{self.campagne.nom}"
        )

# 6. PATIENT =======================================================
class Patient(models.Model):

    TYPE_CHOICES = [
        ('SIMPLE', 'Patient Simple'),
        ('FIDELE', 'Patient Fidèle'),
        ('CONVENTIONNE', 'Patient Conventionné'),
    ]

    TYPE_P = [
        ('NOUVEAU', 'Nouveau/Nouvelle'),
        ('ANCIEN', 'Ancien/Ancienne'),
    ]

    SEXE_CHOICES = [
        ('M', 'Masculin'),
        ('F', 'Féminin'),
    ]

    POSITION_COUPLE = [
        ('PERSONNE_1', 'Personne 1'),
        ('PERSONNE_2', 'Personne 2'),
    ]

    code_patient = models.CharField(
        max_length=20,
        unique=True,
        editable=False
    )

    noms = models.CharField(
        max_length=100,
        verbose_name='Nom complet'
    )

    service = models.ForeignKey(
        'Service',
        on_delete=models.PROTECT,
        related_name='patients',
        null=True,
        blank=True
    )

    sexe = models.CharField(
        max_length=1,
        choices=SEXE_CHOICES
    )

    age = models.CharField(
        max_length=30
    )

    adresse = models.TextField()

    telephone = models.CharField(
        max_length=20
    )

    profession = models.CharField(
        max_length=30,
        null=True,
        blank=True
    )

    # ==========================================================
    # GESTION FINANCIÈRE
    # ==========================================================

    type_patient = models.CharField(
        max_length=15,
        choices=TYPE_CHOICES,
        default='SIMPLE'
    )

    statut_p = models.CharField(
        max_length=15,
        choices=TYPE_P,
        default='NOUVEAU',
        null=True,
        blank=True
    )

    a_carte_fidelite = models.BooleanField(
        default=False,
        verbose_name='Possède une carte de fidélité'
    )

    # ==========================================================
    # RELATION AVEC L'ENTREPRISE
    # ==========================================================

    entreprise = models.ForeignKey(
        'Entreprise',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='patients',
        verbose_name='Entreprise si conventionné'
    )

    # ==========================================================
    # RELATION DIRECTE AVEC UNE CAMPAGNE
    # ==========================================================

    campagne = models.ForeignKey(
        'Campagne',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='patients_inscrits',
        verbose_name='Campagne'
    )

    # ==========================================================
    # RELATION AVEC UN COUPLE
    # ==========================================================

    couple = models.ForeignKey(
        'Couple',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='patients',
        verbose_name='Couple'
    )

    position_couple = models.CharField(
        max_length=15,
        choices=POSITION_COUPLE,
        null=True,
        blank=True,
        verbose_name='Position dans le couple'
    )

    # ==========================================================
    # ÉTAT DU PAIEMENT DE LA FICHE
    # ==========================================================

    fiche_payee = models.BooleanField(
        default=False
    )

    # ==========================================================
    # UTILISATEUR ET DATES
    # ==========================================================

    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='patients_crees'
    )

    date_creation = models.DateTimeField(
        auto_now_add=True
    )

    date_modification = models.DateTimeField(
        auto_now=True
    )

    # ==========================================================
    # GÉNÉRATION DU CODE PATIENT
    # ==========================================================

    def save(self, *args, **kwargs):
        if not self.code_patient:
            annee = timezone.now().year
            prefixe = f'MLY-{annee}-'

            dernier_patient = (
                Patient.objects
                .filter(
                    code_patient__startswith=prefixe
                )
                .order_by('-id')
                .first()
            )

            if dernier_patient:
                dernier_numero = int(
                    dernier_patient.code_patient.split('-')[-1]
                )
                nouveau_numero = dernier_numero + 1
            else:
                nouveau_numero = 1

            self.code_patient = (
                f'{prefixe}{nouveau_numero:04d}'
            )

        super().save(*args, **kwargs)

    # ==========================================================
    # CONSULTATIONS DU PATIENT
    # ==========================================================

    def a_deja_ete_consulte(self):
        return Consultation.objects.filter(
            triage__patient=self
        ).exists()

    def a_une_consultation_en_attente(self):
        return Consultation.objects.filter(
            triage__patient=self,
            consultation_payee=False
        ).exists()

    # ==========================================================
    # ÉTAT ADMINISTRATIF DU PATIENT
    # ==========================================================

    def est_en_regle(self):
        if not self.fiche_payee:
            return False

        if (
            self.a_deja_ete_consulte()
            and self.a_une_consultation_en_attente()
        ):
            return False

        return True

    # ==========================================================
    # AFFICHAGE
    # ==========================================================

    def __str__(self):
        return (
            f'{self.noms} '
            f'({self.code_patient}) - '
            f'{self.get_type_patient_display()}'
        )

    class Meta:
        verbose_name = 'Patient'
        verbose_name_plural = 'Patients'
        ordering = ['-date_creation']

# 
# ====================================================================================================================
#  mise en jour de la dialyse 
#
class PrescriptionDialyse(models.Model):
  

    STATUT = [
        ("EN_ATTENTE_PAIEMENT", "En attente de paiement"),
        ("PAYEE", "Payée"),
        ("VALIDEE", "Validée par le médecin"),
        ("REJETEE", "Rejetée"),
        ("EN_COURS", "En cours"),
        ("TERMINEE", "Terminée"),
    ]

    patient = models.ForeignKey(
        "Patient",
        on_delete=models.CASCADE,
        related_name="prescriptions_dialyse",
        null=True,
        blank=True,
        verbose_name="Patient (système)",
        help_text="À remplir si le patient existe déjà dans le système.",
    )
    nom_patient_externe = models.CharField(
        max_length=150,
        blank=True,
        null=True,
        verbose_name="Nom du patient externe",
        help_text="À remplir si le patient n'existe pas dans le système (externe).",
    )

  

    # --- NOUVEAU : liaison avec Prestation ---
    prestation = models.ForeignKey(
        "Prestation",
        on_delete=models.PROTECT,
        related_name="prescriptions_dialyse",
        verbose_name="Prestation de dialyse",
        help_text="Prestation de catégorie Dialyse.",
        null=True,  # temporairement, pour migrations
        blank=True,
    )

    # --- NOUVEAU : montant total calculé ---
    montant_total = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        verbose_name="Montant total (USD)",
        editable=False,
    )
    # ----------------------------------------

    date_debut = models.DateField(verbose_name="Date de début")
    date_fin = models.DateField(null=True, blank=True, verbose_name="Date de fin")
    frequence_par_semaine = models.PositiveSmallIntegerField(
        help_text="Nombre de séances par semaine",
        verbose_name="Fréquence (séances/semaine)",
    )
    duree_seance_minutes = models.PositiveIntegerField(
        help_text="Durée typique d'une séance en minutes",
        verbose_name="Durée de séance (min)",
    )
    objectif_poids_sec_kg = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Poids cible en kg",
        verbose_name="Poids sec (kg)",
    )

    sexe_patient_externe = models.CharField(
        max_length=1,
        choices=[("M", "Masculin"), ("F", "Féminin")],
        blank=True,
        null=True,
        verbose_name="Sexe (externe)",
    )
    age_patient_externe = models.CharField(
        max_length=10,
        blank=True,
        null=True,
        verbose_name="Âge (externe)",
    )
    telephone_patient_externe = models.CharField(
        max_length=20,
        blank=True,
        null=True,
        verbose_name="Téléphone (externe)",
    )

    statut = models.CharField(
        max_length=30,
        choices=STATUT,
        default="EN_ATTENTE_PAIEMENT",
        verbose_name="Statut",
    )
    remarques = models.TextField(blank=True, verbose_name="Remarques")
    active = models.BooleanField(default=True, verbose_name="Active")

    def clean(self):
        if not self.patient and not self.nom_patient_externe:
            raise ValidationError(
                "Vous devez renseigner soit un patient du système, soit le nom d'un patient externe."
            )
        if self.patient and self.nom_patient_externe:
            raise ValidationError(
                "Vous ne pouvez pas renseigner à la fois un patient du système et un patient externe."
            )

        # Optionnel : vérifier que la prestation est bien de catégorie DIALYSE
        if self.prestation and self.prestation.categorie != "DIALYSE":
            raise ValidationError(
                {"prestation": "La prestation doit appartenir à la catégorie « Dialyse »."}
            )

    def save(self, *args, **kwargs):
        # Calcul automatique du montant total à partir de la prestation
        if self.prestation:
            self.montant_total = self.prestation.prix
        else:
            self.montant_total = Decimal("0.00")
        super().save(*args, **kwargs)

    def __str__(self):
        if self.patient:
            return f"Dialyse {self.prestation} - {self.patient} (Système)"
        return f"Dialyse {self.prestation} - {self.nom_patient_externe} (Externe)"

    class Meta:
        verbose_name = "Prescription de dialyse"
        verbose_name_plural = "Prescriptions de dialyse"
#
# =============================================================================================================
class SeanceDialyse(models.Model):
    STATUT = [
        ("PLANIFIEE", "Planifiée"),
        ("EN_COURS", "En cours"),
        ("TERMINEE", "Terminée"),
        ("ANNULEE", "Annulée"),
    ]

    prescription = models.ForeignKey(
        PrescriptionDialyse,
        on_delete=models.CASCADE,
        related_name="seances",
        verbose_name="Prescription",
    )
    numero_seance = models.PositiveSmallIntegerField(
        help_text="Numéro de la séance dans la prescription",
        verbose_name="Numéro de séance",
    )
    date_heure_debut = models.DateTimeField(default=timezone.now)
    date_heure_fin = models.DateTimeField(null=True, blank=True)
    statut = models.CharField(
        max_length=20,
        choices=STATUT,
        default="PLANIFIEE",
        verbose_name="Statut",
    )

    # Constantes de la séance (prescrites ou ajustées)
    duree_prevue_minutes = models.PositiveIntegerField(
        null=True, blank=True, verbose_name="Durée prévue (min)"
    )
    poids_cible_fin_seance_kg = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True,
        verbose_name="Poids cible fin de séance (kg)",
    )

    # Données cliniques avant
    poids_avant_kg = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True,
        verbose_name="Poids avant (kg)",
    )
    temperature_avant = models.DecimalField(
        max_digits=4, decimal_places=1, null=True, blank=True,
        verbose_name="Température avant (°C)",
    )
    pouls_avant = models.PositiveSmallIntegerField(null=True, blank=True)
    tension_avant = models.CharField(max_length=20, null=True, blank=True)

    # Paramètres machine
    machine = models.CharField(
        max_length=50, blank=True, null=True,
        verbose_name="Machine utilisée",
    )
    filtre = models.CharField(
        max_length=100, blank=True, null=True,
        verbose_name="Type de filtre / dialyseur",
    )
    debit_sang_ml_min = models.PositiveIntegerField(null=True, blank=True)
    debit_dialysat_ml_min = models.PositiveIntegerField(null=True, blank=True)
    anticoagulant = models.CharField(
        max_length=100, blank=True, null=True,
        help_text="Ex: Héparine, dose",
    )

    # Données cliniques après
    poids_apres_kg = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True,
        verbose_name="Poids après (kg)",
    )
    temperature_apres = models.DecimalField(
        max_digits=4, decimal_places=1, null=True, blank=True,
        verbose_name="Température après (°C)",
    )
    pouls_apres = models.PositiveSmallIntegerField(null=True, blank=True)
    tension_apres = models.CharField(max_length=20, null=True, blank=True)

    # Biologie (optionnel)
    uree_avant = models.DecimalField(
        max_digits=6, decimal_places=2, null=True, blank=True
    )
    uree_apres = models.DecimalField(
        max_digits=6, decimal_places=2, null=True, blank=True
    )
    creatinine_avant = models.DecimalField(
        max_digits=6, decimal_places=2, null=True, blank=True
    )
    creatinine_apres = models.DecimalField(
        max_digits=6, decimal_places=2, null=True, blank=True
    )

    # Champs calculés
    poids_perdu_kg = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True, editable=False
    )
    duree_reelle_minutes = models.PositiveIntegerField(
        null=True, blank=True, editable=False
    )

    # Facturation
    facturee = models.BooleanField(default=False, verbose_name="Facturée ?")

    def save(self, *args, **kwargs):
        # Calcul poids perdu
        if self.poids_avant_kg is not None and self.poids_apres_kg is not None:
            self.poids_perdu_kg = self.poids_avant_kg - self.poids_apres_kg

        # Calcul durée réelle
        if self.date_heure_debut and self.date_heure_fin:
            delta = self.date_heure_fin - self.date_heure_debut
            self.duree_reelle_minutes = int(delta.total_seconds() / 60)

        super().save(*args, **kwargs)

    def __str__(self):
        nom_patient = (
            str(self.prescription.patient)
            if self.prescription.patient
            else self.prescription.nom_patient_externe
        )
        return f"Séance #{self.numero_seance} - {nom_patient} - {self.date_heure_debut}"

    class Meta:
        verbose_name = "Séance de dialyse"
        verbose_name_plural = "Séances de dialyse"
        ordering = ["-date_heure_debut"]
        unique_together = ["prescription", "numero_seance"]
#
#
# =================================================================================================
#
class ConsommableDialyse(models.Model):
    nom = models.CharField(
        max_length=150,
        verbose_name="Nom du consommable",
        help_text="Ex: Ligne artério-veineuse, Filtre HF15, Aiguille 16G...",
    )
    reference = models.CharField(
        max_length=50, blank=True, null=True, verbose_name="Référence"
    )
    categorie = models.CharField(
        max_length=100, blank=True, null=True,
        help_text="Ex: Lignes, Filtres, Aiguilles, Kits, Autres",
    )
    actif = models.BooleanField(default=True)
    userConsommableDialyse = models.ForeignKey(User , on_delete=models.SET_NULL , null = True , blank = True , related_name="ConsommableDialyse")

    def __str__(self):
        return f"{self.nom} ({self.categorie or 'Dialyse'})"

    class Meta:
        verbose_name = "Consommable de dialyse"
        verbose_name_plural = "Consommables de dialyse"
        ordering = ["nom"]
#
#
# ======================================================================================

class ConsommationSeance(models.Model):
    """
    Consommation de matériel pour une séance donnée.
    Peut être lié à une prestation pour la facturation.
    """
    seance = models.ForeignKey(
        SeanceDialyse,
        on_delete=models.CASCADE,
        related_name="consommations",
        verbose_name="Séance",
    )
    consommable = models.ForeignKey(
        ConsommableDialyse,
        on_delete=models.CASCADE,
        related_name="consommations",
        verbose_name="Consommable",
    )
    quantite = models.PositiveSmallIntegerField(default=1)
    date_utilisation = models.DateTimeField(default=timezone.now)

    # Lien optionnel vers une prestation (si ce consommable est facturé via une prestation)
    prestation = models.ForeignKey(
        "Prestation",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="consommations_dialyse",
        verbose_name="Prestation associée",
    )

    @property
    def prix_unitaire(self):
        return self.prestation.prix if self.prestation else None

    @property
    def total(self):
        if self.prestation:
            return self.prestation.prix * self.quantite
        return None

    def __str__(self):
        return f"{self.consommable.nom} x{self.quantite} - {self.seance}"

    class Meta:
        verbose_name = "Consommation de séance"
        verbose_name_plural = "Consommations de séance"



class IncidentDialyse(models.Model):
    GRAVITE = [
        ("LEGER", "Léger"),
        ("MODERE", "Modéré"),
        ("GRAVE", "Grave"),
    ]

    seance = models.ForeignKey(
        SeanceDialyse,
        on_delete=models.CASCADE,
        related_name="incidents",
        verbose_name="Séance",
    )
    date_heure = models.DateTimeField(default=timezone.now)
    type_incident = models.CharField(
        max_length=100,
        verbose_name="Type d'incident",
        help_text="Ex: Hypotension, Crampes, Nausées, Vomissements, Malaise...",
    )
    userIncidentDialyse = models.ForeignKey(User , on_delete= models.SET_NULL , null = True , blank=True) 
    gravite = models.CharField(
        max_length=20,
        choices=GRAVITE,
        default="LEGER",
        verbose_name="Gravité",
    )
    description = models.TextField(blank=True)
    action_prise = models.TextField(blank=True)
    soignant = models.CharField(
        max_length=150, blank=True, null=True,
        verbose_name="Soignant ayant renseigné",
    )

    def __str__(self):
        return f"{self.type_incident} ({self.gravite}) - {self.seance}"

    class Meta:
        verbose_name = "Incident de dialyse"
        verbose_name_plural = "Incidents de dialyse"
        ordering = ["-date_heure"]


class ParametrageSeance(models.Model):
    seance = models.ForeignKey(
        SeanceDialyse,
        on_delete=models.CASCADE,
        related_name="parametrages",
        verbose_name="Séance",
    )
    minute_debut = models.PositiveSmallIntegerField(
        help_text="Minute de début par rapport au début de séance (0, 30, 60...)"
    )
    minute_fin = models.PositiveSmallIntegerField(
        help_text="Minute de fin par rapport au début de séance"
    )

    debit_sang_ml_min = models.PositiveIntegerField(null=True, blank=True)
    debit_dialysat_ml_min = models.PositiveIntegerField(null=True, blank=True)
    pression_arterielle = models.CharField(max_length=20, null=True, blank=True)
    pression_veineuse = models.CharField(max_length=20, null=True, blank=True)
    temperature_liquide = models.DecimalField(
        max_digits=4, decimal_places=1, null=True, blank=True
    )
    remarques = models.TextField(blank=True)

    def __str__(self):
        return f"Paramétrage {self.minute_debit}-{self.minute_fin} - {self.seance}"

    class Meta:
        verbose_name = "Paramétrage de séance"
        verbose_name_plural = "Paramétrages de séance"
        ordering = ["seance", "minute_debut"]






# 6. PATIENT =======================================================
class Paiement(models.Model):

    CURRENCY = [
        ('USD', 'USD'),
        ('CDF', 'CDF'),
    ]

    SERVICES = [
        ('FICHE', 'Fiche'),
        ('CAMPAGNE', 'Paiement campagne'),
        ('CONSULTATION', 'Consultation'),
        ('LABO', 'Labo'),
        ('ECHOGRAPHIE', 'Échographie'),
        ('RADIO', 'Radiographie'),
        ('SOIN', 'Soins'),
        ('MATERNITE', 'Maternité'),
        ('DECES', 'Actes de décès'),
        ('EXAMENS', 'Examens'),
        ('CHIRURGIE', 'Chirurgie'),
        ('CARTE_FIDELITE', 'Achat Carte de Fidélité'),
        ('PHARMACIE', 'Pharmacie'),
        ('EXAMEN_EXTERNE', 'Examen Externe'),
        ('ENTREPRISE', 'Paiement Entreprise'),
        ('HOSPITALISATION', 'Hospitalisation'),
        ('DIALYSE', 'Dialyse'),
        ('SEANCE_DIALYSE', 'Séance de dialyse'),
        ('CONSOMMABLE_DIALYSE', 'Consommable dialyse'),
        ('CONS_PRENATALE', 'Consultation Prénatale'),
    ]

    # ==========================================================
    # RELATIONS EXISTANTES
    # ==========================================================

    bloc_op = models.ForeignKey(
        'BlocOperatoire',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='paiements'
    )

    patient = models.ForeignKey(
        'Patient',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='paiements'
    )

    campagne = models.ForeignKey(
        'Campagne',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='paiements'
    )

    couple = models.ForeignKey(
        'Couple',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='paiements'
    )

    demande_examen_externe = models.ForeignKey(
        'DemandeExamenExterne',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='paiements'
    )

    consultation = models.ForeignKey(
        'Consultation',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='paiements'
    )

    dossier_maternite = models.ForeignKey(
        'Maternite',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='paiements'
    )

    deces = models.ForeignKey(
        'Deces',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='paiements'
    )

    session = models.ForeignKey(
        'SessionSoins',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='paiements'
    )

    entreprise = models.ForeignKey(
        'Entreprise',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='paiements'
    )

    hospitalisation = models.ForeignKey(
        'Hospitalisation',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='paiements'
    )

    compte_rendu = models.OneToOneField(
        'CompteRenduAccouchement',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='paiement'
    )

    prescription_dialyse = models.ForeignKey(
        'PrescriptionDialyse',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='paiements'
    )

    seance_dialyse = models.ForeignKey(
        'SeanceDialyse',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='paiements'
    )

    consommation_dialyse = models.ForeignKey(
        'ConsommationSeance',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='paiements'
    )

    consultation_prenatale = models.ForeignKey(
        'ConsultationPrenatale',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='paiements'
    )

    # ==========================================================
    # CHAMPS FINANCIERS
    # ==========================================================

    service = models.CharField(
        max_length=30,
        choices=SERVICES
    )

    montant_verse = models.DecimalField(
        max_digits=15,
        decimal_places=2
    )

    montant_reduction = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('0.00')
    )

    devise = models.CharField(
        max_length=3,
        choices=CURRENCY,
        default='USD'
    )

    date_paiement = models.DateTimeField(
        default=timezone.now
    )

    caissier = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='paiements_enregistres'
    )

    reste_a_payer = models.DecimalField(
        max_digits=15,
        decimal_places=2,
        default=Decimal('0.00'),
        verbose_name='Dette / Reste à payer'
    )

    # ==========================================================
    # CONVERSION DEVISE
    # ==========================================================

    @staticmethod
    def convertir_montant(
        montant,
        devise_source,
        devise_cible
    ):
        """
        Convertit un montant dans la devise de la campagne.
        """

        montant = (
            montant
            or Decimal('0.00')
        )

        if devise_source == devise_cible:
            return montant

        taux = ConfigurationHopital.get_taux()

        if taux <= Decimal('0.00'):
            raise ValidationError(
                "Le taux de change doit être supérieur à zéro."
            )

        if (
            devise_source == 'USD'
            and devise_cible == 'CDF'
        ):
            return montant * taux

        if (
            devise_source == 'CDF'
            and devise_cible == 'USD'
        ):
            return montant / taux

        return montant

    # ==========================================================
    # PAIEMENTS PRÉCÉDENTS DE LA CAMPAGNE
    # ==========================================================

    def paiements_campagne_existants(self):

        paiements = Paiement.objects.filter(
            service='CAMPAGNE',
            campagne=self.campagne
        ).exclude(
            pk=self.pk
        )

        if self.patient_id:

            return paiements.filter(
                patient=self.patient,
                couple__isnull=True
            )

        if self.couple_id:

            return paiements.filter(
                couple=self.couple,
                patient__isnull=True
            )

        return paiements.none()

    # ==========================================================
    # TOTAL DÉJÀ PAYÉ
    # ==========================================================

    def total_deja_paye_campagne(self):

        if not self.campagne:
            return Decimal('0.00')

        total = Decimal('0.00')

        paiements = (
            self.paiements_campagne_existants()
            .only(
                'montant_verse',
                'montant_reduction',
                'devise'
            )
        )

        for paiement in paiements:

            montant_verse = (
                self.convertir_montant(
                    paiement.montant_verse,
                    paiement.devise,
                    self.campagne.devise
                )
            )

            montant_reduction = (
                self.convertir_montant(
                    paiement.montant_reduction,
                    paiement.devise,
                    self.campagne.devise
                )
            )

            total += montant_verse
            total += montant_reduction

        return total

    # ==========================================================
    # MONTANT ACTUEL
    # ==========================================================

    def montant_actuel_campagne(self):

        if not self.campagne:
            return Decimal('0.00')

        montant_verse = (
            self.convertir_montant(
                self.montant_verse,
                self.devise,
                self.campagne.devise
            )
        )

        montant_reduction = (
            self.convertir_montant(
                self.montant_reduction,
                self.devise,
                self.campagne.devise
            )
        )

        return (
            montant_verse
            + montant_reduction
        )

    # ==========================================================
    # VALIDATION
    # ==========================================================

    def clean(self):

        erreurs = {}

        # Paiement de campagne
        if self.service == 'CAMPAGNE':

            if not self.campagne:

                erreurs['campagne'] = (
                    "Le paiement de campagne doit être "
                    "lié à une campagne."
                )

            if not self.patient and not self.couple:

                erreurs['patient'] = (
                    "Le paiement de campagne doit être "
                    "lié à un patient ou à un couple."
                )

            if self.patient and self.couple:

                erreurs['patient'] = (
                    "Le paiement ne peut pas être lié "
                    "à un patient et à un couple en même temps."
                )

            if (
                self.patient
                and self.patient.couple_id
            ):

                erreurs['patient'] = (
                    "Ce patient appartient à un couple. "
                    "Le paiement doit être effectué au niveau du couple."
                )

            if self.montant_verse < Decimal('0.00'):

                erreurs['montant_verse'] = (
                    "Le montant versé ne peut pas être négatif."
                )

            if self.montant_reduction < Decimal('0.00'):

                erreurs['montant_reduction'] = (
                    "La réduction ne peut pas être négative."
                )

            if self.campagne:

                montant_campagne = (
                    self.campagne.prix_forfait
                )

                total_deja_paye = (
                    self.total_deja_paye_campagne()
                )

                montant_actuel = (
                    self.montant_actuel_campagne()
                )

                total_apres_paiement = (
                    total_deja_paye
                    + montant_actuel
                )

                if total_apres_paiement > montant_campagne:

                    reste_actuel = max(
                        Decimal('0.00'),
                        montant_campagne - total_deja_paye
                    )

                    erreurs['montant_verse'] = (
                        "Le montant dépasse le reste à payer. "
                        f"Reste autorisé : {reste_actuel} "
                        f"{self.campagne.devise}."
                    )

        # Paiement de dialyse
        if self.service == 'DIALYSE':

            if not self.prescription_dialyse:

                erreurs['prescription_dialyse'] = (
                    "Le paiement de dialyse doit être lié "
                    "à une prescription de dialyse."
                )

        # Paiement d'une séance de dialyse
        if self.service == 'SEANCE_DIALYSE':

            if not self.seance_dialyse:

                erreurs['seance_dialyse'] = (
                    "Le paiement de séance doit être lié "
                    "à une séance de dialyse."
                )

        # Paiement d'un consommable de dialyse
        if self.service == 'CONSOMMABLE_DIALYSE':

            if not self.consommation_dialyse:

                erreurs['consommation_dialyse'] = (
                    "Le paiement consommable doit être lié "
                    "à une consommation de séance."
                )

        # Paiement consultation prénatale
        if self.service == 'CONS_PRENATALE':

            if not self.consultation_prenatale:

                erreurs['consultation_prenatale'] = (
                    "Le paiement de consultation prénatale "
                    "doit être lié à une consultation."
                )

        # Montants généraux
        if self.montant_verse < Decimal('0.00'):

            erreurs['montant_verse'] = (
                "Le montant versé ne peut pas être négatif."
            )

        if self.montant_reduction < Decimal('0.00'):

            erreurs['montant_reduction'] = (
                "La réduction ne peut pas être négative."
            )

        if erreurs:
            raise ValidationError(erreurs)

    # ==========================================================
    # CALCUL DU RESTE À PAYER POUR UNE CAMPAGNE
    # ==========================================================

    def calculer_reste_campagne(self):

        if (
            self.service != 'CAMPAGNE'
            or not self.campagne
        ):
            return Decimal('0.00')

        montant_campagne = (
            self.campagne.prix_forfait
        )

        total_deja_paye = (
            self.total_deja_paye_campagne()
        )

        montant_actuel = (
            self.montant_actuel_campagne()
        )

        reste = (
            montant_campagne
            - total_deja_paye
            - montant_actuel
        )

        return max(
            Decimal('0.00'),
            reste
        )

    # ==========================================================
    # MISE À JOUR DE LA FICHE PATIENT
    # ==========================================================

    def mettre_a_jour_fiche_patient(self):

        if (
            self.service != 'CAMPAGNE'
            or self.reste_a_payer > Decimal('0.00')
        ):
            return

        # Paiement d'un patient individuel
        if self.patient:

            self.patient.fiche_payee = True

            self.patient.save(
                update_fields=[
                    'fiche_payee'
                ]
            )

        # Paiement d'un couple
        elif self.couple:

            self.couple.patients.update(
                fiche_payee=True
            )

    # ==========================================================
    # ENREGISTREMENT
    # ==========================================================

    def save(self, *args, **kwargs):

        is_new = self.pk is None

        # ======================================================
        # FICHE
        # ======================================================

        if self.service == 'FICHE':

            # Garde ici ta logique existante pour FICHE
            pass

        # ======================================================
        # CAMPAGNE
        # ======================================================

        if (
            self.service == 'CAMPAGNE'
            and self.campagne
            and (
                self.patient
                or self.couple
            )
        ):

            self.reste_a_payer = (
                self.calculer_reste_campagne()
            )

        # ======================================================
        # CONSULTATION
        # ======================================================

        if self.service == 'CONSULTATION':

            # Garde ici ta logique existante
            # pour CONSULTATION
            pass

        # ======================================================
        # MATERNITE
        # ======================================================

        if self.service == 'MATERNITE':

            # Garde ici ta logique existante
            # pour MATERNITE
            pass

        # ======================================================
        # DIALYSE
        # ======================================================

        if self.service == 'DIALYSE':

            # Garde ici ta logique existante
            # pour DIALYSE
            pass

        # ======================================================
        # SEANCE DIALYSE
        # ======================================================

        if self.service == 'SEANCE_DIALYSE':

            # Garde ici ta logique existante
            # pour SEANCE_DIALYSE
            pass

        # ======================================================
        # CONSOMMABLE DIALYSE
        # ======================================================

        if self.service == 'CONSOMMABLE_DIALYSE':

            # Garde ici ta logique existante
            # pour CONSOMMABLE_DIALYSE
            pass

        # ======================================================
        # HOSPITALISATION
        # ======================================================

        if self.service == 'HOSPITALISATION':

            # Garde ici ta logique existante
            # pour HOSPITALISATION
            pass

        # ======================================================
        # ENTREPRISE
        # ======================================================

        if self.service == 'ENTREPRISE':

            # Garde ici ta logique existante
            # pour ENTREPRISE
            pass

        # ======================================================
        # CONSULTATION PRÉNATALE
        # ======================================================

        if (
            self.service == 'CONS_PRENATALE'
            and self.consultation_prenatale
        ):

            cpn = self.consultation_prenatale

            if cpn.prestation:

                total_due = (
                    cpn.prestation.prix
                    or Decimal('0.00')
                )

            else:

                total_due = Decimal('0.00')

            paiements_existants = (
                cpn.paiements
                .exclude(pk=self.pk)
            )

            total_deja_verse = (
                paiements_existants.aggregate(
                    total=Sum('montant_verse')
                )['total']
                or Decimal('0.00')
            )

            total_deja_reduit = (
                paiements_existants.aggregate(
                    total=Sum('montant_reduction')
                )['total']
                or Decimal('0.00')
            )

            total_paye_actuel = (
                total_deja_verse
                + self.montant_verse
                + total_deja_reduit
                + self.montant_reduction
            )

            self.reste_a_payer = max(
                Decimal('0.00'),
                total_due - total_paye_actuel
            )

            cpn.est_payee = (
                self.reste_a_payer
                <= Decimal('0.00')
            )

            if cpn.est_payee:

                cpn.date_paiement = timezone.now()
                cpn.mode_paiement = self.devise

            cpn.save(
                update_fields=[
                    'est_payee',
                    'date_paiement',
                    'mode_paiement',
                ]
            )

        # ======================================================
        # ENREGISTREMENT DU PAIEMENT
        # ======================================================

        super().save(*args, **kwargs)

        # ======================================================
        # MISE À JOUR DU PATIENT OU DU COUPLE
        # ======================================================

        self.mettre_a_jour_fiche_patient()

        # ======================================================
        # CRÉATION DE LA FACTURE
        # ======================================================

        if is_new:

            Facture.objects.create(
                paiement=self,
                numero_facture=(
                    f'FAC-'
                    f'{timezone.now().strftime("%y%m%d")}-'
                    f'{self.id}'
                )
            )

    # ==========================================================
    # AFFICHAGE
    # ==========================================================

    def __str__(self):

        return (
            f'{self.service} - '
            f'{self.montant_verse} '
            f'{self.devise}'
        )

    class Meta:

        verbose_name = 'Paiement'
        verbose_name_plural = 'Paiements'

        ordering = [
            '-date_paiement'
        ]
# 8. FACTURE =======================================================
class Facture(models.Model):
    paiement = models.OneToOneField(Paiement, on_delete=models.CASCADE, related_name='facture_liee')
    numero_facture = models.CharField(max_length=50, unique=True)
    date_emission = models.DateTimeField(default=timezone.now)

    def __str__(self):
        return f"Facture {self.numero_facture} ({self.paiement.get_service_display()})"



# =================================================================================================================
class SessionSoins(models.Model):
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE)
    date_creation = models.DateTimeField(auto_now_add=True)
    est_payee = models.BooleanField(default=False)
    
    @property
    def total_a_payer(self):
        return sum(item.prix_facture for item in self.items.all())

    def __str__(self):
        return f"Session de {self.patient.noms} du {self.date_creation.strftime('%d/%m/%Y')}"

class LigneFacture(models.Model):
    session = models.ForeignKey(SessionSoins, related_name="items", on_delete=models.CASCADE)
    prestation = models.ForeignKey(Prestation, on_delete=models.CASCADE)
    quantite = models.PositiveIntegerField(default=1)
    prix_facture = models.DecimalField(max_digits=10, decimal_places=2)

    def save(self, *args, **kwargs):
        if not self.prix_facture:
            self.prix_facture = self.prestation.prix * self.quantite
        super().save(*args, **kwargs)
        
# 9. SIGNES VITAUX ==================================================
class SigneVital(models.Model):
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name='signes_vitaux')
    temperature = models.DecimalField(max_digits=4, decimal_places=1) 
    poids = models.DecimalField(max_digits=5, decimal_places=2) 
    tension_arterielle = models.CharField(max_length=10) 
    frequence_cardiaque = models.IntegerField()
    frequence_respiratoire = models.IntegerField(null=True, blank=True)
    saturation_oxygene = models.IntegerField(null=True, blank=True) 
    date_prelevement = models.DateTimeField(default=timezone.now)
    infirmier = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    est_consulte = models.BooleanField(default=False)
    session = models.ForeignKey(SessionSoins, on_delete=models.CASCADE, related_name='signes_vitaux', null=True)

    def __str__(self):
        return f"Signes vitaux de {self.patient.noms} le {self.date_prelevement}"



# 10. CONSULTATION ==================================================
class Consultation(models.Model):
    # Propriété pour accéder facilement au patient
    @property
    def patient(self):
        return self.triage.patient

    triage = models.OneToOneField(SigneVital, db_index=True, on_delete=models.CASCADE)
    medecin = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    motif_consultation = models.TextField(verbose_name="Motif")
    antecedent = models.TextField(null = True , blank = True,verbose_name='antecedent de la malade') 
    histoire_maladie = models.TextField(verbose_name="Histoire de la maladie")
    examen_physique = models.TextField(verbose_name="Examen physique")
    complement_d_anamnese = models.CharField(max_length=200, null=True)
    hypothese_diagnostique = models.TextField(verbose_name="Hypothèse diagnostique")
    date_creation = models.DateTimeField(default=timezone.now)
    
    consultation_payee = models.BooleanField(default=False, verbose_name="Consultation payée")

    session = models.OneToOneField(SessionSoins, on_delete=models.CASCADE, null=True)
    
    

    @property
    def est_accessible(self):
        return self.session.est_payee if self.session else False

    def __str__(self):
        return f"Consultation de {self.triage.patient.noms} le {self.date_creation.strftime('%d/%m/%Y')}"

    @property
    def total_examens_a_payer(self):
        examens_lies = self.examens.all()
        return sum((ex.prestation.prix * ex.quantite) for ex in examens_lies if ex.prestation and ex.prestation.prix)

    @property
    def est_accessible(self):
        return self.consultation_payee

# 11. DEMANDE EXAMEN ===============================================
class DemandeExamen(models.Model): 
    STATUT = [
        ('EN_ATTENTE', 'En attente'),
        ('TERMINE', 'Terminé'),
        ('ANNULE', 'Annulé'),
    ]
    
    consultation = models.ForeignKey(Consultation, related_name='examens', on_delete=models.CASCADE)
    prestation = models.ForeignKey(Prestation, on_delete=models.PROTECT)
    indication = models.TextField(blank=True, help_text="Note du médecin pour le technicien")
    resultat = models.TextField(blank=True, null=True)
    image_resultat = models.ImageField(upload_to='resultats_examens/', blank=True, null=True)
    
    # Informations sur la réalisation de l'examen
    technicien = models.ForeignKey(
        settings.AUTH_USER_MODEL, 
        related_name='examens_realises', 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True
    ) 

      # ----------------------------------------------
  # Fichier PDF ou Word avec les résultats
  # ----------------------------------------------
    fichier_resultat = models.FileField(upload_to='resultats_examens/', blank=True, null=True)
    statut = models.CharField(max_length=20, choices=STATUT, default='EN_ATTENTE')
    date_demande = models.DateTimeField(default=timezone.now)
    date_realisation = models.DateTimeField(null=True, blank=True)
    quantite = models.PositiveIntegerField(default=1)

    def __str__(self):
        # Utilisation d'une structure sécurisée pour éviter les erreurs si la relation est nulle
        try:
            nom_patient = self.consultation.triage.patient.noms
        except (AttributeError, ObjectDoesNotExist):
            nom_patient = "Patient inconnu"
            
        return f"{self.prestation.libelle} pour {nom_patient}"

class Ordonnance(models.Model):
    TYPE_CHOICES = [('URGENCE', 'Ordonnance d’Urgence'), ('DEFINITIVE', 'Ordonnance Définitive')]
    
    consultation = models.ForeignKey('Consultation', on_delete=models.CASCADE)
    date_prescrite = models.DateTimeField(default=timezone.now)
    type_ordonnance = models.CharField(max_length=20, choices=TYPE_CHOICES, default='URGENCE')
    diagnostic = models.CharField(max_length=255, blank=True)
    observation = models.TextField(blank=True)

    def __str__(self):
        # Utilisation d'une structure sécurisée pour éviter les erreurs de type DoesNotExist
        try:
            nom_patient = self.consultation.triage.patient.noms
        except (AttributeError, ObjectDoesNotExist):
            nom_patient = "Patient non identifié"
            
        return f"Ordonnance {self.get_type_ordonnance_display()} - {nom_patient}"

class Medicament(models.Model):
    # Utilisation des guillemets pour éviter l'erreur de référence circulaire
    ordonnance = models.ForeignKey('Ordonnance', on_delete=models.CASCADE, related_name='medicaments')
    nom = models.CharField(max_length=255)
    posologie = models.CharField(max_length=255)
    duree = models.CharField(max_length=100)
    
    STATUT_CHOICES = [('EN_COURS', 'En cours'), ('STOPPE', 'Stoppé')]
    statut = models.CharField(max_length=20, choices=STATUT_CHOICES, default='EN_COURS')

    def __str__(self):
        return f"{self.nom} ({self.statut})"





# 13. LIGNE MEDICAMENT =============================================
class LigneMedicament(models.Model):
    STATUT_MEDOC = [
        ('EN_COURS', 'En cours'),
        ('STOPPE', 'Stoppé / Changé'),
    ]
    
    # Utilisez un related_name unique pour éviter les conflits
    ordonnance = models.ForeignKey(
        'Ordonnance', 
        related_name='lignes_medicaments', 
        on_delete=models.CASCADE
    )
    
    nom_medicament = models.CharField(max_length=200)
    posologie = models.CharField(max_length=200, help_text="ex: 1 tab 3 fois par jour")
    duree = models.CharField(max_length=100, help_text="ex: 5 jours")
    statut = models.CharField(max_length=20, choices=STATUT_MEDOC, default='EN_COURS')
    motif_arret = models.TextField(blank=True, null=True, help_text="Pourquoi le médecin a changé ce médicament")
    date_modification = models.DateTimeField(default=timezone.now)

    def __str__(self):
        return f"{self.nom_medicament} - {self.statut}"

# 14. DEPENSE ======================================================
class Depense(models.Model):
    CURRENCY = [('USD', 'USD'), ('CDF', 'CDF')]
    CATEGORIES = [
        ('LABO_REACTIF', 'Réactifs & Matériel Labo'),
        ('PHARMA_STOCK', 'Achat Stock Pharmacie'),
        ('CARBURANT', 'Carburant Générateur'),
        ('MAINTENANCE', 'Maintenance & Réparations'),
        ('ADMIN', 'Frais Administratifs & Bureau'),
        ('SALAIRE', 'Avances & Salaires Personnel'),
        ('AUTRE', 'Autre dépense'),
    ]

    motif = models.CharField(max_length=50, choices=CATEGORIES, verbose_name="Motif")
    description = models.TextField(blank=True, null=True)
    montant = models.DecimalField(max_digits=15, decimal_places=2)
    devise = models.CharField(max_length=3, choices=CURRENCY, default='USD')
    date_depense = models.DateTimeField(default=timezone.now)
    auteur = models.ForeignKey('auth.User', on_delete=models.PROTECT, verbose_name="Enregistré par")
    beneficiaire = models.CharField(max_length=150, blank=True, null=True, verbose_name="Bénéficiaire")

    class Meta:
        verbose_name = "Dépense"
        verbose_name_plural = "Dépenses"

    def clean(self):
        # Correction 1 : Retrait de l'import circulaire de Paiement (on l'appelle directement)
        # Correction 2 : Utilisation d'un entier 0 à la place du float 0.0 pour éviter le TypeError avec Decimal
        total_entrees = Paiement.objects.filter(devise=self.devise).aggregate(
            total=Sum('montant_verse')
        )['total'] or 0

        toutes_les_depenses = Depense.objects.filter(devise=self.devise)
        if self.pk:
            toutes_les_depenses = toutes_les_depenses.exclude(pk=self.pk)
            
        total_sorties = toutes_les_depenses.aggregate(total=Sum('montant'))['total'] or 0

        solde_disponible = total_entrees - total_sorties

        if self.montant > solde_disponible:
            raise ValidationError(
                f"Opération refusée. Solde de caisse insuffisant en {self.devise}. "
                f"Disponible : {solde_disponible:.2f} {self.devise}. "
                f"Montant demandé : {self.montant:.2f} {self.devise}."
            )

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Dépense {self.id} - {self.montant} {self.devise} ({self.get_motif_display()})"

# ==============================================================================================================
# epargne 
class CaisseEpargne(models.Model):
    CURRENCY = [('USD', 'USD'), ('CDF', 'CDF')]
    
    OBJET_EPARGNE = [
        ('INVESTISSEMENT', 'Investissement'),
        ('URGENCE', "Fonds d'urgence"),
        ('EQUIPEMENT', 'Achat équipement'),
        ('PROJET', 'Projet spécial'),
        ('RESERVE', 'Réserve générale'),
        ('AUTRE', 'Autre'),
    ]
    
    # Lier à un paiement spécifique (optionnel, tu peux aussi faire sans)
    paiement = models.ForeignKey(
        'Paiement',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='epargnes',
        verbose_name="Paiement source (optionnel)"
    )
    
    objet = models.CharField(
        max_length=30,
        choices=OBJET_EPARGNE,
        default='RESERVE',
        verbose_name="Objectif de l'épargne"
    )
    description = models.TextField(
        blank=True,
        null=True,
        verbose_name="Description"
    )
    montant_epargne = models.DecimalField(
        max_digits=15,
        decimal_places=2,
        verbose_name="Montant à épargner"
    )
    devise = models.CharField(
        max_length=3,
        choices=CURRENCY,
        default='USD',
        verbose_name="Devise"
    )
    date_epargne = models.DateTimeField(
        default=timezone.now,
        verbose_name="Date"
    )
    caissier = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        verbose_name="Caissier"
    )
    est_actif = models.BooleanField(
        default=True,
        verbose_name="Épargne active"
    )
    
    class Meta:
        verbose_name = "Caisse d'Épargne"
        verbose_name_plural = "Caisses d'Épargne"
        ordering = ['-date_epargne']
    
    @classmethod
    def get_solde_disponible(cls, devise='USD'):
        """Calcule automatiquement le solde disponible"""
        from .models import Paiement, Depense
        
        total_entrees = Paiement.objects.filter(
            devise=devise
        ).aggregate(total=Sum('montant_verse'))['total'] or Decimal('0.00')
        
        total_depenses = Depense.objects.filter(
            devise=devise
        ).aggregate(total=Sum('montant'))['total'] or Decimal('0.00')
        
        total_epargnes = CaisseEpargne.objects.filter(
            devise=devise,
            est_actif=True
        ).aggregate(total=Sum('montant_epargne'))['total'] or Decimal('0.00')
        
        solde = total_entrees - total_depenses - total_epargnes
        return solde
    
    def clean(self):
        # Vérifier que le montant est positif
        if self.montant_epargne <= 0:
            raise ValidationError("Le montant doit être supérieur à 0.")
        
        # Vérifier le solde disponible AUTOMATIQUEMENT
        solde_disponible = self.get_solde_disponible(self.devise)
        
        # Si modification, exclure cette épargne du calcul
        if self.pk:
            solde_disponible += self.montant_epargne
        
        if self.montant_epargne > solde_disponible:
            raise ValidationError(
                f"❌ Solde insuffisant en {self.devise} !\n"
                f"💰 Solde disponible : {solde_disponible:.2f} {self.devise}\n"
                f"📦 Montant demandé : {self.montant_epargne:.2f} {self.devise}\n"
                f"❗ Il vous manque : {self.montant_epargne - solde_disponible:.2f} {self.devise}"
            )
    
    def save(self, *args, **kwargs):
        self.full_clean()  # Validation automatique
        super().save(*args, **kwargs)
    
    def __str__(self):
        return f"📦 {self.objet} - {self.montant_epargne} {self.devise} ({self.date_epargne.strftime('%d/%m/%Y')})"

# 15. HOSPITALISATION ET CHAMBRES ==================================
class TypeChambre(models.Model):
    libelle = models.CharField(max_length=100)
    # Utilisation de DecimalField pour la précision monétaire
    prix_nuitée = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)

    def __str__(self):
        return self.libelle

class Chambre(models.Model):
    # En ajoutant default="", Django ne vous posera plus la question
    nom = models.CharField(max_length=50, default="Sans nom") 
    type_chambre = models.ForeignKey(TypeChambre, on_delete=models.CASCADE)
    est_active = models.BooleanField(default=True)

    def __str__(self):
        return self.nom

class Lit(models.Model):
    chambre = models.ForeignKey(Chambre, related_name='lits', on_delete=models.CASCADE)
    nom_lit = models.CharField(max_length=50)
    est_occupe = models.BooleanField(default=False)
    est_actif = models.BooleanField(default=True)


    def __str__(self) :
        return self.nom_lit

# =====================================================================
# hospitalisation 


class Hospitalisation(models.Model):
    # Statuts de l'hospitalisation
    STATUT_CHOICES = [
        ('EN_COURS', 'En cours'),
        ('TERMINE', 'Terminé'),
        ('ANNULE', 'Annulé'),
    ]

    patient = models.ForeignKey('Patient', on_delete=models.CASCADE, related_name='sejours')
    lit = models.ForeignKey('Lit', on_delete=models.PROTECT, related_name='occupations')
    date_entree = models.DateTimeField(default=timezone.now)
    date_sortie = models.DateTimeField(null=True, blank=True)
    motif_admission = models.TextField()
    statut = models.CharField(max_length=20, choices=STATUT_CHOICES, default='EN_COURS')
    observations = models.TextField(blank=True, null=True)
    est_actif = models.BooleanField(default=True)
    
    # Champ pour suivre l'état de paiement en base
    est_payee = models.BooleanField(default=False)

    def save(self, *args, **kwargs):
        """
        Logique automatique : met à jour l'état du lit lors de l'enregistrement.
        """
        if self.statut == 'EN_COURS':
            self.lit.est_occupe = True
        elif self.statut == 'TERMINE' or self.statut == 'ANNULE':
            self.lit.est_occupe = False
            
        self.lit.save()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Hosp. {self.patient.noms} - Lit {self.lit.nom_lit}"

    @property
    def prix_par_jour(self):
        # Accède au prix défini dans le TypeChambre via la chambre du lit
        return self.lit.chambre.type_chambre.prix_nuitée

    @property
    def nombre_jours(self):
        """Calcule la durée de l'hospitalisation."""
        date_fin = self.date_sortie.date() if self.date_sortie else timezone.now().date()
        date_deb = self.date_entree.date()
        delta = date_fin - date_deb
        return max(1, delta.days)

    @property
    def cout_total(self):
        """Calcule le coût total basé sur le nombre de jours."""
        return Decimal(str(self.nombre_jours)) * Decimal(str(self.prix_par_jour))

    def get_reste_a_payer(self):
        """
        Calcule le reste à payer en tenant compte des paiements et réductions.
        L'utilisation de quantize(Decimal('0.01')) garantit une précision monétaire.
        """
        total_paye = self.paiements.aggregate(Sum('montant_verse'))['montant_verse__sum'] or 0
        total_reduit = self.paiements.aggregate(Sum('montant_reduction'))['montant_reduction__sum'] or 0
        
        reste = self.cout_total - (Decimal(str(total_paye)) + Decimal(str(total_reduit)))
        
        # On retourne max 0.00 et on arrondit à 2 décimales
        return max(Decimal('0.00'), reste.quantize(Decimal('0.01')))

    class Meta:
        verbose_name = "Hospitalisation"
        verbose_name_plural = "Hospitalisations"


# ==============================================================================================
# 
class SuiviQuotidien(models.Model):
    hospitalisation = models.ForeignKey(
        Hospitalisation,
        on_delete=models.CASCADE,
        related_name='suivis_journaliers'  # ✅ utilisé par hosp.suivis_journaliers
    )
    infirmier = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        verbose_name="Infirmier"
    )
    
    # Évolution quotidienne
    date_suivi = models.DateTimeField(auto_now_add=True)
    etat_general = models.TextField(verbose_name="État général du patient")
    constantes_du_jour = models.TextField(verbose_name="Constantes (TA, Pouls, Temp...)")
    soins_effectues = models.TextField(verbose_name="Soins et médicaments administrés")
    
    # Champs rapides pour affichage des constantes
    ta = models.CharField(
        max_length=20,
        verbose_name="TA",
        default="N/A"
    )
    pouls = models.CharField(
        max_length=20,
        verbose_name="Pouls",
        default="N/A"
    )
    temp = models.CharField(
        max_length=20,
        verbose_name="Temp (°C)",
        default="N/A"
    )

    class Meta:
        verbose_name = "Suivi Quotidien"
        verbose_name_plural = "Suivis Quotidiens"
        ordering = ['-date_suivi']

    def __str__(self):
        return f"Suivi de {self.hospitalisation.patient.noms} le {self.date_suivi.strftime('%d/%m/%Y')}"

# =============================================================================================
#
class Kardex(models.Model):
    hospitalisation = models.ForeignKey('Hospitalisation', on_delete=models.CASCADE, related_name='kardex_items')
    medicament = models.CharField(max_length=200 , null = True)
    posologie = models.CharField(max_length=100 , null = True)
    voie_administration = models.CharField(max_length=50 , null = True)
    date_prescription = models.DateTimeField(auto_now_add=True , null = True)
    est_actif = models.BooleanField(default=True , null = True)

    def __str__(self):
        return f"{self.medicament} - {self.hospitalisation.patient.noms}"

    def get_admin_pour_jour(self, date):
        return self.administrations.filter(date_admin=date).first()

class AdministrationKardex(models.Model):
    """Ce modèle enregistre si le médicament a été administré pour une date donnée"""
    kardex = models.ForeignKey(Kardex, on_delete=models.CASCADE, related_name='administrations')
    date_admin = models.DateField() # Exemple : 23/06/2026
    
    matin = models.BooleanField(default=False)
    midi = models.BooleanField(default=False)
    soir = models.BooleanField(default=False)

    class Meta:
        # Empêche d'avoir deux fois la même date pour le même médicament
        unique_together = ('kardex', 'date_admin')

# =======================================================================================
#
class RendezVous(models.Model):
    hospitalisation = models.ForeignKey('Hospitalisation', on_delete=models.CASCADE)
    date_rdv = models.DateTimeField()
    motif = models.CharField(max_length=200)
    note = models.TextField(blank=True, null=True)
    
    # Nouveau champ pour enregistrer l'utilisateur
    enregistre_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True
    )

    def est_urgent(self):
        # On calcule la différence entre la date du RDV et maintenant
        delta = self.date_rdv - timezone.now()
        # Alerte si le rendez-vous est dans moins de 24h (86400 secondes) 
        # et qu'il n'est pas encore passé
        return 0 < delta.total_seconds() < 86400

    def __str__(self):
        return f"RDV pour {self.hospitalisation.patient.noms} le {self.date_rdv}"

# =======================================================================================
# Entreprise
# =======================================================================================
class Entreprise(models.Model):
    nom = models.CharField(max_length=255, verbose_name="Nom de l'entreprise")
    contact_responsable = models.CharField(max_length=100, verbose_name="Numéro du responsable")
    date_enregistrement = models.DateTimeField(default=timezone.now, verbose_name="Date d'enregistrement")
    dette_mensuelle = models.DecimalField(
        max_digits=15,
        decimal_places=2,
        default=Decimal('0.00'),
        verbose_name="Dette mensuelle", 
        null = True , 
        blank = True
    )

    def __str__(self):
        return self.nom



## ==================================================================================
# model maternite 
class Maternite(models.Model):
    # Liste des groupes sanguins autorisés
    GROUPE_SANGUIN_CHOICES = [
        ('A+', 'A+'), ('A-', 'A-'),
        ('B+', 'B+'), ('B-', 'B-'),
        ('AB+', 'AB+'), ('AB-', 'AB-'),
        ('O+', 'O+'), ('O-', 'O-'),
    ]

    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name='dossiers_maternite')
    date_admission = models.DateTimeField(auto_now_add=True)
    terme_prevu = models.DateField()
    
    # Utilisation des 'choices' ici
    groupe_sanguin = models.CharField(
        max_length=3, 
        choices=GROUPE_SANGUIN_CHOICES,
        default='O+'
    )
    
    enregistre_par = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    est_paye = models.BooleanField(default=False, verbose_name="Frais d'ouverture réglés")

    def __str__(self):
        return f"Maternité de {self.patient.noms} - {self.date_admission.strftime('%d/%m/%Y')}"


# =======================================================================================
#
# model ConsultationMaternite 
class ConsultationMaternite(models.Model):
    # Lien vers le dossier de maternité spécifique
    dossier_maternite = models.ForeignKey(Maternite, on_delete=models.CASCADE, related_name='consultations')
    
    date_consultation = models.DateTimeField(auto_now_add=True)
    poids = models.DecimalField(max_digits=5, decimal_places=2, verbose_name="Poids (kg)")
    tension_arterielle = models.CharField(max_length=10, verbose_name="Tension artérielle")
    hauteur_uterine = models.IntegerField(verbose_name="Hauteur utérine (cm)")
    bruits_cardiaques_foetaux = models.CharField(max_length=20, verbose_name="BCF")
    notes = models.TextField(blank=True, null=True, verbose_name="Notes médicales")
    
    # Médecin/Infirmier ayant fait la consultation
    effectue_par = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)

    def __str__(self):
        return f"Consultation du {self.date_consultation.strftime('%d/%m/%Y')} pour {self.dossier_maternite.patient.noms}"

    # Pour facturer automatiquement la consultation lors de sa saisie
    prestation = models.ForeignKey(
        Prestation, 
        on_delete=models.SET_NULL, 
        null=True, 
        limit_choices_to={'categorie': 'CONS_MAT'}
    )

    


# ========================================================================================================================
class ConsultationPrenatale(models.Model):
    """
    Chaque consultation prénatale est un acte payant lié à un dossier de maternité.
    Le paiement est géré via le modèle Paiement.
    """
    # Lien vers le dossier de maternité (obligatoire)
    dossier_maternite = models.ForeignKey(
        'Maternite',
        on_delete=models.CASCADE,
        related_name='consultations_prenatales',
        verbose_name="Dossier de maternité"
    )

    # Numéro de la consultation (1 à 7)
    numero_consultation = models.PositiveIntegerField(
        help_text="Numéro de la consultation (1 à 7)"
    )

    # Dates
    date_prevue = models.DateField(null=True, blank=True)
    date_consultation = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Date de la consultation"
    )

    # Données cliniques de base
    poids = models.DecimalField(
        max_digits=5, decimal_places=2,
        verbose_name="Poids (kg)",
        null=True, blank=True
    )
    tension_arterielle = models.CharField(
        max_length=10,
        verbose_name="Tension artérielle",
        null=True, blank=True
    )
    hauteur_uterine = models.IntegerField(
        verbose_name="Hauteur utérine (cm)",
        null=True, blank=True
    )
    bruits_cardiaques_foetaux = models.CharField(
        max_length=20,
        verbose_name="BCF",
        null=True, blank=True
    )
    notes = models.TextField(
        blank=True, null=True, verbose_name="Notes médicales"
    )

    # Professionnel ayant réalisé la consultation
    effectue_par = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        verbose_name="Réalisé par"
    )

    # Facturation - Liaison avec Prestation
    prestation = models.ForeignKey(
        'Prestation',
        on_delete=models.SET_NULL,
        null=True,
        limit_choices_to={'categorie': 'CONS_MAT'},
        verbose_name="Prestation de consultation"
    )

    # État du paiement (synchronisé avec le modèle Paiement)
    est_payee = models.BooleanField(default=False)
    date_paiement = models.DateTimeField(null=True, blank=True)
    mode_paiement = models.CharField(
        max_length=20,
        choices=[
            ('espece', 'Espèces'),
            ('mobile', 'Mobile Money'),
            ('carte', 'Carte'),
            ('assurance', 'Assurance'),
            ('gratuit', 'Gratuit'),
        ],
        null=True, blank=True,
        verbose_name="Mode de paiement"
    )

    observations = models.TextField(blank=True, verbose_name="Observations administratives")

    class Meta:
        ordering = ['dossier_maternite', 'numero_consultation']
        unique_together = ['dossier_maternite', 'numero_consultation']
        verbose_name = "Consultation prénatale"
        verbose_name_plural = "Consultations prénatales"

    def __str__(self):
        patient_nom = self.dossier_maternite.patient.noms if hasattr(self.dossier_maternite, 'patient') else '???'
        return f"CPN n°{self.numero_consultation} - {patient_nom} - {self.date_consultation.strftime('%d/%m/%Y')}"

    @property
    def patient(self):
        # Accéder facilement au patient via le dossier de maternité
        return self.dossier_maternite.patient

    @property
    def total_deja_paye(self):
        """
        Total déjà payé pour cette CPN (versements + réductions).
        """
        total = self.paiements.aggregate(
            total_verse=Sum('montant_verse'),
            total_reduction=Sum('montant_reduction')
        )
        total_verse = total['total_verse'] or Decimal('0.00')
        total_reduction = total['total_reduction'] or Decimal('0.00')
        return total_verse + total_reduction

    @property
    def reste_a_payer(self):
        """
        Reste à payer pour cette CPN.
        """
        total_due = self.prestation.prix if self.prestation else Decimal('0.00')
        return max(Decimal('0.00'), total_due - self.total_deja_paye)

    def marquer_payee(self, mode='espece'):
        """
        Marque la consultation comme payée.
        """
        self.est_payee = True
        self.date_paiement = timezone.now()
        self.mode_paiement = mode
        self.save()

    def save(self, *args, **kwargs):
        # Si la prestation est gratuite, marquer comme payée
        if self.prestation and hasattr(self.prestation, 'prix'):
            if self.prestation.prix == 0:
                self.est_payee = True
                self.mode_paiement = 'gratuit'
        super().save(*args, **kwargs)

# =======================================================================================================
#
class Deces(models.Model):
    # Gestion de l'identité du défunt
    patient = models.ForeignKey('Patient', on_delete=models.SET_NULL, null=True, blank=True)
    nom_patient_externe = models.CharField(max_length=255, null=True, blank=True)
    
    # Informations biographiques (du certificat)
    date_naissance = models.DateField(verbose_name="Date de naissance")
    lieu_naissance = models.CharField(max_length=100, verbose_name="Lieu de naissance")
    
    # Adresse du défunt
    adresse_avenue = models.CharField(max_length=100, verbose_name="Avenue")
    adresse_numero = models.CharField(max_length=20, verbose_name="Numéro")
    adresse_quartier = models.CharField(max_length=100, verbose_name="Quartier")
    adresse_commune = models.CharField(max_length=100, verbose_name="Commune")
    
    # Informations sur le décès
    date_deces = models.DateTimeField(verbose_name="Date et heure du décès")
    cause_deces = models.TextField(verbose_name="Cause du décès")
    
    # Informations médicales et certification
    etablissement = models.CharField(max_length=255, default="Hôpital Paradis Center")
    certifie_par = models.CharField(max_length=255, verbose_name="Nom du médecin")
    numero_cnom = models.CharField(max_length=50, verbose_name="Numéro CNOM du médecin")
    
    # Métadonnées
    notes = models.TextField(blank=True)
    date_enregistrement = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        nom = self.patient.nom if self.patient else self.nom_patient_externe
        return f"Décès : {nom} - {self.date_deces.strftime('%d/%m/%Y')}"

    class Meta:
        verbose_name = "Certificat de décès"
        verbose_name_plural = "Certificats de décès"



# ====================================================================
# ORIENTATION 
class Orientation(models.Model):
    DESTINATIONS = (
        ('PHARMACIE', 'Pharmacie'),
        ('HOSPITALISATION', 'Hospitalisation'),
        ('SALLE_SOINS', 'Salle de Soins'),
        ('BLOC_OPERATOIRE', 'Bloc Opératoire'),
        ('ACCOUCHEMENT', 'Accouchement'),  # Ajout de l'option ici
        ('SORTIE', 'Sortie/Retour à domicile'),
    )

    consultation = models.OneToOneField(
        Consultation, 
        on_delete=models.CASCADE, 
        related_name='orientation'
    )
    # QUI oriente ?
    medecin_orientateur = models.ForeignKey(
        settings.AUTH_USER_MODEL, 
        on_delete=models.SET_NULL, 
        null=True, 
        related_name='orientations_effectuees'
    )
    destination = models.CharField(max_length=50, choices=DESTINATIONS)
    observation = models.TextField(blank=True, null=True)
    date_orientation = models.DateTimeField(auto_now_add=True)
    est_admis = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.consultation.triage.patient.noms} orienté vers {self.get_destination_display()} par Dr. {self.medecin_orientateur.username}"



# ============================================================================================
#
#
class SoinOccasionnel(models.Model):
    paiement = models.ForeignKey(
        'Paiement', 
        on_delete=models.CASCADE, 
        related_name="soins_lies" # Permet de faire paiement.soins_lies.all()
    )
    nom_patient = models.CharField(max_length=200)
    prestation = models.ForeignKey('Prestation', on_delete=models.CASCADE)
    date_soin = models.DateTimeField(auto_now_add=True)
    effectue_par = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    est_effectue = models.BooleanField(default=False)

    def __str__(self):
        return f"Soin: {self.nom_patient} - {self.prestation.libelle}"


# =======================================================================================================================
#
# GESTION DE PHARMACIE 
#
# =======================================================================================================================

class ProduitPharmacie(models.Model):
    DEVISE_CHOICES = [('USD', 'USD'), ('CDF', 'CDF')]
    
    nom = models.CharField(max_length=200, verbose_name="Nom commercial / DCI")
    forme = models.CharField(max_length=100)
    dosage = models.CharField(max_length=50)
    categorie = models.CharField(max_length=100)
    unites_par_carton = models.PositiveIntegerField(default=1)
    devise = models.CharField(max_length=3, choices=DEVISE_CHOICES, default='USD')
    prix_achat_unitaire = models.DecimalField(max_digits=12, decimal_places=2)
    prix_vente_unitaire = models.DecimalField(max_digits=12, decimal_places=2)
    enregistre_par = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    date_enregistrement = models.DateTimeField(auto_now_add=True)
    stock_initial = models.PositiveIntegerField(default=0)

    class Meta:
        unique_together = ('nom', 'forme', 'dosage')

    def __str__(self):
        return f"{self.nom} - {self.dosage}"

    @property
    def prix_vente_cdf(self):
        return self.prix_vente_unitaire * ConfigurationHopital.get_taux()

# --- 3. LOT ---
class LotPharmacie(models.Model):
    produit = models.ForeignKey('ProduitPharmacie', related_name='les_lots', on_delete=models.CASCADE)
    numero_lot = models.CharField(max_length=100)
    quantite_initiale = models.PositiveIntegerField(default=0)
    quantite_actuelle = models.PositiveIntegerField(default=0)
    date_peremption = models.DateField()
    date_entree = models.DateField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.pk:
            self.quantite_actuelle = self.quantite_initiale
        super().save(*args, **kwargs)

    class Meta:
        ordering = ['date_peremption']

    def __str__(self):
        return f"{self.produit.nom} | Lot: {self.numero_lot} | Stock: {self.quantite_actuelle}"


# --- 4. MOUVEMENT DE STOCK ---
class MouvementStock(models.Model):
    TYPE_MOUVEMENT = (('ENTREE', 'Entrée'), ('SORTIE', 'Sortie'), ('AJUSTEMENT', 'Ajustement'))
    
    lot = models.ForeignKey(LotPharmacie, on_delete=models.PROTECT, related_name='mouvements')
    type_mouvement = models.CharField(max_length=20, choices=TYPE_MOUVEMENT)
    quantite_unites = models.IntegerField()
    effectue_par = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    date_mouvement = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        # CORRECTION : On ne modifie plus le stock ici.
        # Le mouvement est juste un historique.
        super().save(*args, **kwargs)

# --- 5. SORTIE PHARMACIE ---
class SortiePharmacie(models.Model):
    paiement = models.ForeignKey(
        'Paiement',
        on_delete=models.CASCADE,
        related_name='les_sorties',
        null=True, blank=True  # car on peut sortir avant de payer
    )
    lot = models.ForeignKey(
        'LotPharmacie',
        on_delete=models.PROTECT,
        related_name='sorties'
    )
    quantite_vendue = models.PositiveIntegerField()

    # Nouveau champ pour lier à l'hospitalisation
    hospitalisation = models.ForeignKey(
        'Hospitalisation',
        on_delete=models.CASCADE,
        related_name='sorties_pharmacie',
        null=True, blank=True  # rétro-compatible avec les anciennes sorties
    )

    date_sortie = models.DateTimeField(auto_now_add=True)
    vendu_par = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT
    )

    def save(self, *args, **kwargs):
        # On ne gère le stock que lors de la création (première sauvegarde)
        is_new = self.pk is None

        with transaction.atomic():
            if is_new:
                # Verrouillage du lot pour éviter les problèmes de concurrence
                lot_verrouille = LotPharmacie.objects.select_for_update().get(pk=self.lot.pk)

                if lot_verrouille.quantite_actuelle < self.quantite_vendue:
                    raise ValueError(f"Stock insuffisant pour le lot {self.lot.numero_lot}.")

                # Décrémentation du stock
                lot_verrouille.quantite_actuelle -= self.quantite_vendue
                lot_verrouille.save(update_fields=['quantite_actuelle'])

            # Sauvegarde de la sortie (création ou modification)
            super().save(*args, **kwargs)

            # Création du mouvement d'historique uniquement à la création
            if is_new:
                MouvementStock.objects.create(
                    lot=self.lot,
                    type_mouvement='SORTIE',
                    quantite_unites=-self.quantite_vendue,
                    effectue_par=self.vendu_par
                )

    def __str__(self):
        return f"{self.lot.produit.nom} – {self.quantite_vendue} – {self.hospitalisation}"

# ******************************************************************************************************************** 
# 
# FIN DE LA PARTIE PHARMACIE 
#
# *********************************************************************************************************************


class BlocOperatoire(models.Model):
    STATUT_CHOICES = [
        ('EN_ATTENTE', 'En attente'),
        ('EN_COURS', 'En cours'),
        ('TERMINE', 'Terminé'),
        ('ANNULE', 'Annulé'),
    ]

    # Relation avec la consultation pour garder l'historique médical
    consultation = models.OneToOneField('Consultation', on_delete=models.CASCADE, related_name='bloc_op')
    
    # Informations pré-opératoires
    constantes_pre_op = models.TextField(verbose_name="Constantes pré-opératoires")
    date_programmee = models.DateTimeField(default=timezone.now)
    
    # Informations opératoires (remplies après l'acte)
    acte_realise = models.TextField(blank=True, null=True, verbose_name="Compte-rendu opératoire")
    chirurgien = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='chirurgies_realisees')
    
    # Suivi
    statut = models.CharField(max_length=20, choices=STATUT_CHOICES, default='EN_ATTENTE')
    date_fin = models.DateTimeField(null=True, blank=True)

    prestation = models.ForeignKey(
        'Prestation', 
        on_delete=models.SET_NULL, 
        null=True, 
        limit_choices_to={'categorie': 'CHIR'},
        verbose_name="Type d'intervention"
    )

    def __str__(self):
        return f"Bloc: {self.consultation.triage.patient.noms} - {self.statut}"

# ===============================================================================
# ACCOUCHEMENT 


class CompteRenduAccouchement(models.Model):
    consultation = models.OneToOneField(Consultation, on_delete=models.CASCADE, related_name='cr_accouchement')
    
    # Liaison avec la prestation (Forfait Maternité)
    prestation = models.ForeignKey(
        Prestation, 
        on_delete=models.SET_NULL, 
        null=True, 
        limit_choices_to={'categorie': 'MAT'},
        verbose_name="Forfait / Prestation Maternité"
    )
    
    type_accouchement = models.CharField(
        max_length=20, 
        choices=[('NATUREL', 'Accouchement Simple (Voie basse)'), ('CESARIENNE', 'Accouchement par Césarienne')]
    )
    details_acte = models.TextField(verbose_name="Détails de l'intervention / Rapport")
    date_creation = models.DateTimeField(auto_now_add=True)
    auteur = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)

    def __str__(self):
        return f"CR Accouchement - {self.consultation.triage.patient.noms}"
# ===================================================================================================

class FicheAccouchement(models.Model):
    consultation = models.ForeignKey(
        'Consultation',
        on_delete=models.CASCADE,
        related_name='fiches_accouchement'
    )
    prestation = models.ForeignKey(
        'Prestation',
        on_delete=models.SET_NULL,
        null=True,
        limit_choices_to={'categorie': 'MAT'},
        verbose_name="Forfait Maternité"
    )
    
    # === I. IDENTITÉ ===
    type_accouchement = models.CharField(
        max_length=20,
        choices=[('NATUREL', 'Accouchement Naturel'), ('CESARIENNE', 'Césarienne')],
        verbose_name="Type d'accouchement"
    )
    sexe_bebe = models.CharField(
        max_length=1,
        choices=[('M', 'Masculin'), ('F', 'Féminin')],
        verbose_name="Sexe du bébé"
    )
    poids_bebe = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        verbose_name="Poids du bébé (kg)"
    )
    score_apgar = models.CharField(
        max_length=10,
        blank=True,
        null=True,
        verbose_name="Score Apgar (ex: 7/7)"
    )
    heure_naissance = models.TimeField(
        blank=True,
        null=True,
        verbose_name="Heure de naissance"
    )
    age_gestationnel = models.CharField(
        max_length=50,
        blank=True,
        null=True,
        verbose_name="Age gestationnel (ex: 39 semaines)"
    )
    groupe_sanguin = models.CharField(
        max_length=10,
        blank=True,
        null=True,
        verbose_name="Groupe sanguin et Rhésus"
    )
    crier = models.CharField(
        max_length=10,
        choices=[('OUI', 'Oui'), ('NON', 'Non')],
        blank=True,
        null=True,
        verbose_name="Le bébé a-t-il crié ?"
    )
    mode_accouchement = models.CharField(
        max_length=50,
        blank=True,
        null=True,
        verbose_name="Par (ex: Voie Basse, Césarienne)"
    )
    
    # === ATCD MÈRE ===
    pgad = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name="PGAD (ex: 3e Geste, 2e Pare)"
    )
    cpn = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name="CPN (Consultations Prénatales)"
    )
    iug = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name="IUG (ex: 2 semaines avant accouchement)"
    )
    rpm = models.CharField(
        max_length=50,
        blank=True,
        null=True,
        verbose_name="RPM (Rupture des Membranes)"
    )
    fievre = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name="Fièvre (avant, pendant, après)"
    )
    aspect_la = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name="Aspect du liquide amniotique"
    )
    pathologie_morbide = models.TextField(
        blank=True,
        null=True,
        verbose_name="Pathologie morbide"
    )
    medicament_recu = models.TextField(
        blank=True,
        null=True,
        verbose_name="Médicaments reçus avant accouchement"
    )
    
    # === II. TRANSFERT & HABILLEMENT ===
    mode_transfert = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name="Mode de transfert"
    )
    habillement = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name="Habillement du bébé"
    )
    ca = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name="CA (ex: Excellent)"
    )
    selle = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name="Selle"
    )
    
    # === III. EXAMEN PHYSIQUE ===
    crane = models.TextField(
        blank=True,
        null=True,
        verbose_name="Crâne"
    )
    conjonctive = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name="Conjonctive"
    )
    poumons = models.TextField(
        blank=True,
        null=True,
        verbose_name="Poumons"
    )
    saturation = models.CharField(
        max_length=50,
        blank=True,
        null=True,
        verbose_name="Saturation O2"
    )
    indice_silverman = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name="Indice de Silverman (si SDRNN)"
    )
    membre = models.TextField(
        blank=True,
        null=True,
        verbose_name="Membres"
    )
    organes_genitaux = models.TextField(
        blank=True,
        null=True,
        verbose_name="Organes génitaux externes"
    )
    autres_organes = models.TextField(
        blank=True,
        null=True,
        verbose_name="Autres organes (malformations)"
    )
    autres_informations = models.TextField(
        blank=True,
        null=True,
        verbose_name="Autres informations"
    )
    
    # === IV. EXAMEN NEUROLOGIQUE ===
    # Comportement
    vigilance = models.CharField(
        max_length=50,
        blank=True,
        null=True,
        verbose_name="Vigilance (bonne, faible, émoussée)"
    )
    cri = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name="Cri (fort, faible, bref, plaintif)"
    )
    motilite_spontanee = models.CharField(
        max_length=50,
        blank=True,
        null=True,
        verbose_name="Motilité spontanée"
    )
    motilite_provoquee = models.CharField(
        max_length=50,
        blank=True,
        null=True,
        verbose_name="Motilité provoquée"
    )
    
    # Tonus - Composante passive
    attitude_repos = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name="Attitude au repos"
    )
    manoeuvre_echarpe = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name="Manoeuvre de l'écharpe"
    )
    retour_flexion_avantbras = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name="Retour en flexion de l'avant-bras"
    )
    angle_poplite = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name="Angle poplité"
    )
    talon_oreille = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name="Rapprochement talon-oreille"
    )
    
    # Tonus - Composante active
    redressement_tete = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name="Redressement de la tête"
    )
    redressement_globale = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name="Redressement globale MI et tronc"
    )
    manœuvre_tire_assis = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name="Manoeuvre du tiré-assis"
    )
    
    # Réflexes archaïques
    succion_deglutition = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name="Succion-déglutition"
    )
    tendance_mordre = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name="Tendance à mordre"
    )
    grasping = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name="Grasping"
    )
    moro = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name="Réflexe de Moro"
    )
    extension_croisee = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name="Extension croisée"
    )
    galant = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name="Réflexe de Galant"
    )
    incurvation = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name="Incurvation"
    )
    
    # === V. APPRÉCIATION ===
    age_clinique = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name="Age clinique du nouveau-né"
    )
    finnstrom = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name="FINNSTROM (si asphyxie)"
    )
    thompson = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name="THOMPSON"
    )
    appreciation_terme = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name="Terme (prématuré, eutrophique, post-terme)"
    )
    appreciation_poids = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name="Poids (hypotrophe, macrosome, etc.)"
    )
    
    # === VI. DIAGNOSTIC & CONDUITE ===
    diagnostic = models.TextField(
        blank=True,
        null=True,
        verbose_name="Diagnostic"
    )
    programme = models.TextField(
        blank=True,
        null=True,
        verbose_name="Programme / Plan"
    )
    conduite_a_tenir = models.TextField(
        blank=True,
        null=True,
        verbose_name="Conduite à tenir"
    )
    examens_demandes = models.TextField(
        blank=True,
        null=True,
        verbose_name="Examens demandés (NFS, CRP, etc.)"
    )
    
    # === CHAMPS COMMUNS ===
    notes = models.TextField(
        blank=True,
        null=True,
        verbose_name="Notes / Complications"
    )
    date_creation = models.DateTimeField(auto_now_add=True)
    auteur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        verbose_name="Auteur de la fiche"
    )


    def __str__(self):
        return f"Fiche Accouchement - {self.consultation.triage.patient.noms}"

# ====================================================================
class ClientExterne(models.Model):
    # Juste le nécessaire pour identifier la personne de passage
    noms = models.CharField(max_length=150, verbose_name="Nom complet")
    TYPESEXE = [
        ('M', 'Masculin') , 
        ('F' , 'Feminin')
    ]
    sexe = models.CharField(max_length = 20 , choices = TYPESEXE , blank=True, null=True)
    poids = models.CharField(max_length = 15 , blank=True, null=True)
    age = models.CharField(max_length = 15 , blank=True, null=True)
    telephone = models.CharField(max_length=20, blank=True, null=True)
    medecin_demandeur = models.CharField(max_length= 40 , null = True , blank= True )
    date_enregistrement = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"{self.noms} (Externe)"

class DemandeExamenExterne(models.Model):
    STATUT_CHOICES = [('EN_ATTENTE', 'En attente'), ('PAYE', 'Payé'), ('TERMINE', 'Terminé')]
    
    # On lie à la personne de passage, pas au Patient du système
    client = models.ForeignKey(ClientExterne, on_delete=models.CASCADE, related_name='demandes')
    prestations = models.ManyToManyField('Prestation', verbose_name="Examens choisis")
    
    total_a_payer = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    statut = models.CharField(max_length=15, choices=STATUT_CHOICES, default='EN_ATTENTE')
    date_demande = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Demande pour {self.client.noms} - {self.statut}"



class ExamenExterneResultat(models.Model):
    # Lien vers la demande globale (le contenant principal)
    demande = models.ForeignKey(
        'DemandeExamenExterne', 
        on_delete=models.CASCADE, 
        related_name='resultats_examens'
    )
    # L'examen spécifique (ex: Hémogramme, Échographie abdominale)
    prestation = models.ForeignKey('Prestation', on_delete=models.CASCADE)
    
    # Détails du résultat
    statut = models.CharField(
        max_length=20, 
        default='EN_ATTENTE', 
        choices=[('EN_ATTENTE', 'En attente'), ('TERMINE', 'Terminé')]
    )
    rapport = models.TextField(verbose_name="Résultat / Rapport d'examen")
    date_resultat = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Résultat: {self.prestation.libelle} - {self.demande.client.noms}"

    class Meta:
        verbose_name = "Résultat d'examen externe"
        verbose_name_plural = "Résultats des examens externes"





class OrdonnanceExterne(models.Model):
    """Ordonnance destinée à un client externe"""
    # Liaison avec le client externe au lieu du patient interne
    client = models.ForeignKey(ClientExterne, on_delete=models.CASCADE, related_name='ordonnances_externes')
    medecin = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    date_creation = models.DateTimeField(auto_now_add=True)
    note_globale = models.TextField(blank=True, null=True, help_text="Instructions générales")
    
    class Meta:
        verbose_name = "Ordonnance Client Externe"
        ordering = ['-date_creation']

    def __str__(self):
        return f"Ordonnance #{self.id} - {self.client.noms}"

class OrdonnanceItem(models.Model):
    """Détails des médicaments ou examens"""
    ordonnance = models.ForeignKey(OrdonnanceExterne, on_delete=models.CASCADE, related_name='items')
    designation = models.CharField(max_length=255, verbose_name="Médicament ou Examen")
    posologie = models.TextField(verbose_name="Posologie / Instructions")
    quantite = models.CharField(max_length=50, blank=True, null=True, verbose_name="Quantité")

    def __str__(self):
        return f"{self.designation} pour {self.ordonnance.client.noms}"


# ========================================================================================
#
class OrdonnanceSortie(models.Model):
    hospitalisation = models.OneToOneField(
        Hospitalisation, 
        on_delete=models.CASCADE, 
        related_name='ordonnance_sortie'
    )
    date_creation = models.DateTimeField(auto_now_add=True)
    
    # Contenu détaillé
    prescriptions = models.TextField(verbose_name="Médicaments prescrits")
    recommandations = models.TextField(verbose_name="Conseils et hygiène de vie")
    date_prochain_rdv = models.DateField(null=True, blank=True, verbose_name="Date de suivi")
    
    # Médecin émetteur (optionnel, selon votre gestion des utilisateurs)
    medecin_nom = models.CharField(max_length=255, blank=True)

    def __str__(self):
        return f"Sortie - {self.hospitalisation.patient.noms}"

    class Meta:
        verbose_name = "Ordonnance de Sortie"
        verbose_name_plural = "Ordonnances de Sortie"



# ==============================================================================
#
#
class CategorieEquipement(models.Model):
    """Ex: Lits, Respirateurs, Moniteurs"""
    nom = models.CharField(max_length=100)

    def __str__(self):
        return self.nom

class Equipement(models.Model):
    ETAT_CHOICES = [
        ('bon', 'En bon état'),
        ('panne', 'En panne'),
        ('maintenance', 'En maintenance'),
        ('reforme', 'À réformer'),
    ]

    nom = models.CharField(max_length=100)
    numero_serie = models.CharField(max_length=100, unique=True)
    categorie = models.ForeignKey(CategorieEquipement, on_delete=models.CASCADE)
    etat = models.CharField(max_length=20, choices=ETAT_CHOICES, default='bon')
    
    # Lien vers votre Service existant (en supposant qu'il soit importé)
    # Remplacez 'votre_app.Service' par le chemin réel de votre modèle
    service = models.ForeignKey('Service', on_delete=models.SET_NULL, null=True, blank=True)
    
    date_acquisition = models.DateField()
    date_derniere_maintenance = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.nom} - {self.numero_serie}"

    class Meta:
        verbose_name = "Équipement"
        verbose_name_plural = "Équipements"

class InterventionMaintenance(models.Model):
    """Historique des pannes et réparations"""
    equipement = models.ForeignKey(Equipement, on_delete=models.CASCADE, related_name='maintenances')
    description_panne = models.TextField()
    date_panne = models.DateTimeField(auto_now_add=True)
    date_reparation = models.DateTimeField(null=True, blank=True)
    repare = models.BooleanField(default=False)
    technicien = models.CharField(max_length=100, blank=True)

    def __str__(self):
        return f"Maintenance sur {self.equipement.nom} - {'Réparé' if self.repare else 'En cours'}"
    


# ================================================================================
#
# archivage des informations 
class PatientArchive(models.Model):
    """
    Modèle gérant l'historique d'archivage des dossiers patients en format PDF.
    Chaque fois qu'un utilisateur archive un dossier, une nouvelle instance
    est enregistrée ici avec le document PDF associé.
    """
    # Liaison avec le patient existant (Clé étrangère)
    patient = models.ForeignKey(
        'Patient', # Utilisez la chaîne 'Patient' ou le modèle importé
        on_delete=models.CASCADE, 
        related_name='archives',
        verbose_name="Patient concerné"
    )
    
    # Date et heure de la création de l'archive (automatique)
    archived_at = models.DateTimeField(
        auto_now_add=True, 
        verbose_name="Date d'archivage"
    )
    
    # Le fichier PDF sauvegardé physiquement sur le serveur
    # Les fichiers seront rangés dans un dossier 'patient_archives' au sein de votre dossier MEDIA_ROOT
    pdf_file = models.FileField(
        upload_to='patient_archives/', 
        verbose_name="Fichier PDF de l'archive"
    )
    
    # L'utilisateur (médecin, secrétaire...) ayant déclenché l'archivage
    archived_by = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        verbose_name="Archivé par"
    )

    class Meta:
        verbose_name = "Archive de Patient"
        verbose_name_plural = "Archives de Patients"
        ordering = ['-archived_at'] # Affiche les archives de la plus récente à la plus ancienne

    def __str__(self):
        return f"Archive de {self.patient.noms} - {self.archived_at.strftime('%d/%m/%Y %H:%M')}"


# ==========================================
# 1. LES SHIFTS (QUARTS DE TRAVAIL)
# ==========================================
class Shift(models.Model):
    libelle = models.CharField(max_length=100, verbose_name="Nom du shift") # ex: Matin, Après-midi, Garde Nuit
    heure_debut = models.TimeField(verbose_name="Heure de début attendue")
    heure_fin = models.TimeField(verbose_name="Heure de fin attendue")
    marge_retard = models.IntegerField(default=15, verbose_name="Marge de retard (en minutes)")

    def __str__(self):
        return f"{self.libelle} ({self.heure_debut.strftime('%H:%M')} - {self.heure_fin.strftime('%H:%M')})"


# ==========================================
# 2. LE PLANNING (HORAIRE ATTENDU)
# ==========================================
class Planning(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="plannings", verbose_name="Agent")
    shift = models.ForeignKey(Shift, on_delete=models.CASCADE, verbose_name="Shift")
    date = models.DateField(verbose_name="Date planifiée")

    class Meta:
        unique_together = ('user', 'date') # Un agent ne peut avoir qu'un seul shift par jour
        ordering = ['-date', 'user']

    def __str__(self):
        return f"{self.user.get_full_name() or self.user.username} - {self.date} ({self.shift.libelle})"


# ==========================================
# 3. LE POINTAGE / PRÉSENCE (RÉEL)
# ==========================================
class Presence(models.Model):
    STATUT_CHOICES = [
        ('PRESENT', 'Présent (À l\'heure)'),
        ('RETARD', 'En Retard'),
        ('ABSENT', 'Absent'),
    ]

    planning = models.OneToOneField(Planning, on_delete=models.CASCADE, related_name="presence", verbose_name="Planning associé")
    heure_arrivee = models.TimeField(null=True, blank=True, verbose_name="Heure d'arrivée réelle")
    heure_depart = models.TimeField(null=True, blank=True, verbose_name="Heure de départ réelle")
    statut = models.CharField(max_length=15, choices=STATUT_CHOICES, default='ABSENT')
    note = models.TextField(blank=True, null=True, verbose_name="Commentaires/Justifications")

    def __str__(self):
        return f"Présence de {self.planning.user.username} le {self.planning.date} - {self.get_statut_display()}"

    def calculer_statut(self):
        """
        Calcule automatiquement si l'agent est à l'heure ou en retard 
        par rapport à l'heure de début de son shift et la marge autorisée.
        """
        if not self.heure_arrivee:
            self.statut = 'ABSENT'
            return

        # On compare l'heure réelle d'arrivée avec l'heure théorique du shift
        heure_theorique = self.planning.shift.heure_debut
        marge = self.planning.shift.marge_retard

        # Conversion en minutes pour simplifier le calcul
        minutes_theorique = heure_theorique.hour * 60 + heure_theorique.minute
        minutes_reelle = self.heure_arrivee.hour * 60 + self.heure_arrivee.minute

        limite_retard = minutes_theorique + marge

        if minutes_reelle > limite_retard:
            self.statut = 'RETARD'
        else:
            self.statut = 'PRESENT'


#
# ==================================================================================================================================
class SuiviJournalier(models.Model):
    """
    Suivi journalier médical (évolution clinique) réalisé par le médecin.
    """

    hospitalisation = models.ForeignKey(
        'Hospitalisation',
        on_delete=models.CASCADE,
        related_name='suivis_journalier_medecin'  # différent de SuiviQuotidien
    )

    auteur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name="Médecin",
        related_name='suivis_medecin'  # optionnel mais pratique pour retrouver les suivis d'un médecin
    )

    date_suivi = models.DateTimeField(auto_now_add=True)

    # Commentaire médical / évolution clinique
    commentaire = models.TextField(verbose_name="Évolution clinique / commentaire")

    class Meta:
        verbose_name = "Suivi Journalier (Médecin)"
        verbose_name_plural = "Suivis Journaliers (Médecin)"
        ordering = ['-date_suivi']

    def __str__(self):
        return f"Suivi médical de {self.hospitalisation.patient.noms} le {self.date_suivi.strftime('%d/%m/%Y')}"


# ======================================================================================================================================
# ======================================================================================================================================
class ResultatCampagne(models.Model):

    STATUT_EN_ATTENTE = 'EN_ATTENTE'
    STATUT_EN_COURS = 'EN_COURS'
    STATUT_TERMINE = 'TERMINE'
    STATUT_VALIDE = 'VALIDE'

    STATUTS = [
        (
            STATUT_EN_ATTENTE,
            'En attente'
        ),
        (
            STATUT_EN_COURS,
            'En cours'
        ),
        (
            STATUT_TERMINE,
            'Terminé'
        ),
        (
            STATUT_VALIDE,
            'Validé'
        ),
    ]

    campagne = models.ForeignKey(
        'Campagne',
        on_delete=models.CASCADE,
        related_name='resultats_campagne',
        verbose_name='Campagne'
    )

    campagne_prestation = models.ForeignKey(
        'CampagnePrestation',
        on_delete=models.PROTECT,
        related_name='resultats',
        verbose_name='Prestation de campagne'
    )

    patient = models.ForeignKey(
        'Patient',
        on_delete=models.CASCADE,
        related_name='resultats_campagne',
        verbose_name='Patient'
    )

    resultat = models.TextField(
        blank=True,
        null=True,
        verbose_name='Résultat'
    )

    unite = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name='Unité'
    )

    observation = models.TextField(
        blank=True,
        null=True,
        verbose_name='Observation'
    )

    statut = models.CharField(
        max_length=20,
        choices=STATUTS,
        default=STATUT_EN_ATTENTE,
        verbose_name='Statut'
    )

    technicien = models.ForeignKey(
        'auth.User',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='resultats_campagne_saisis',
        verbose_name='Technicien'
    )

    date_saisie = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='Date de saisie'
    )

    date_validation = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='Date de validation'
    )

    valide_par = models.ForeignKey(
        'auth.User',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='resultats_campagne_valides',
        verbose_name='Validé par'
    )

    def __str__(self):

        return (
            f'{self.patient.noms} - '
            f'{self.campagne_prestation.prestation.libelle}'
        )

    class Meta:

        verbose_name = 'Résultat de campagne'
        verbose_name_plural = 'Résultats de campagne'

        constraints = [
            models.UniqueConstraint(
                fields=[
                    'patient',
                    'campagne',
                    'campagne_prestation'
                ],
                name='unique_resultat_patient_campagne_prestation'
            )
        ]


# ===================================================================================================================
class ConsultationCampagne(models.Model):

    patient = models.ForeignKey(
        'Patient',
        on_delete=models.CASCADE,
        related_name='consultations_campagne',
        verbose_name='Patient'
    )

    campagne = models.ForeignKey(
        'Campagne',
        on_delete=models.PROTECT,
        related_name='consultations_campagne',
        verbose_name='Campagne'
    )

    medecin = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='consultations_campagne_medecin',
        verbose_name='Médecin'
    )

    date_consultation = models.DateTimeField(
        default=timezone.now,
        verbose_name='Date de consultation'
    )

    observation = models.TextField(
        blank=True,
        null=True,
        verbose_name='Observation médicale'
    )

    diagnostic = models.TextField(
        blank=True,
        null=True,
        verbose_name='Diagnostic'
    )

    medicaments = models.TextField(
        blank=True,
        null=True,
        verbose_name='Médicaments prescrits'
    )

    note = models.TextField(
        blank=True,
        null=True,
        verbose_name='Note médicale'
    )

    def __str__(self):

        return (
            f'Consultation campagne - '
            f'{self.patient.noms} - '
            f'{self.campagne.nom}'
        )

    class Meta:

        verbose_name = 'Consultation campagne'
        verbose_name_plural = 'Consultations campagne'

        ordering = [
            '-date_consultation'
        ]

        constraints = [
            models.UniqueConstraint(
                fields=[
                    'patient',
                    'campagne',
                ],
                name='unique_consultation_campagne_patient'
            )
        ]



#

#
# -------------------------------------------------------------
#
# --------- 22/10/

# ==========================================================
# DATE ET HEURE ACTUELLES
# ----------------------------------------------------------
# Ces deux fonctions marchent que USE_TZ soit True ou False.
# ==========================================================

# ==========================================================
# DATE ET HEURE ACTUELLES
# ----------------------------------------------------------
# Ces deux fonctions marchent que USE_TZ soit True ou False.
# ==========================================================

def maintenant_locale():

  maintenant = timezone.now()

  # Si Django utilise les fuseaux horaires, on convertit
  if timezone.is_aware(maintenant):
    maintenant = timezone.localtime(maintenant)

  return maintenant


def date_du_jour():
  return maintenant_locale().date()


# ==========================================================
# RENDEZ-VOUS DONNE PAR LE MEDECIN
# ==========================================================

class RendezVousDocteur(models.Model):

  STATUT_CHOICES = [
    ('PLANIFIE', 'Planifié'),
    ('HONORE', 'Honoré (le patient est venu)'),
    ('MANQUE', 'Manqué (le patient n\'est pas venu)'),
    ('ANNULE', 'Annulé'),
  ]

  # ------------------------------------------------
  # Patient qui reçoit le rendez-vous
  # ------------------------------------------------
  patient = models.ForeignKey(
    'Patient',
    on_delete=models.CASCADE,
    related_name='rendez_vous_docteur',
    verbose_name='Patient'
  )

  # ------------------------------------------------
  # Médecin qui donne le rendez-vous
  # ------------------------------------------------
  medecin = models.ForeignKey(
    settings.AUTH_USER_MODEL,
    on_delete=models.PROTECT,
    related_name='rendez_vous_donnes',
    verbose_name='Médecin'
  )

  # ------------------------------------------------
  # Consultation pendant laquelle le rendez-vous
  # a été donné (facultatif)
  # ------------------------------------------------
  consultation = models.ForeignKey(
    'Consultation',
    on_delete=models.SET_NULL,
    null=True,
    blank=True,
    related_name='rendez_vous',
    verbose_name='Consultation liée'
  )

  # ------------------------------------------------
  # Date et heure du rendez-vous
  # ------------------------------------------------
  date_rdv = models.DateField(
    verbose_name='Date du rendez-vous'
  )

  heure_rdv = models.TimeField(
    verbose_name='Heure du rendez-vous'
  )

  # ------------------------------------------------
  # Informations complémentaires
  # ------------------------------------------------
  motif = models.CharField(
    max_length=255,
    verbose_name='Motif du rendez-vous'
  )

  notes = models.TextField(
    blank=True,
    default='',
    verbose_name='Notes du médecin'
  )

  statut = models.CharField(
    max_length=10,
    choices=STATUT_CHOICES,
    default='PLANIFIE',
    verbose_name='Statut'
  )

  date_creation = models.DateTimeField(
    auto_now_add=True,
    verbose_name='Date de création'
  )

  date_modification = models.DateTimeField(
    auto_now=True,
    verbose_name='Dernière modification'
  )

  # ------------------------------------------------
  # Validation
  # ------------------------------------------------
  def clean(self):

    erreurs = {}

    # Un nouveau rendez-vous planifié ne peut pas
    # être dans le passé
    if (
      self.pk is None
      and self.statut == 'PLANIFIE'
      and self.date_rdv
      and self.heure_rdv
    ):

      maintenant = maintenant_locale()

      if (
        self.date_rdv < maintenant.date()
        or (
          self.date_rdv == maintenant.date()
          and self.heure_rdv < maintenant.time()
        )
      ):
        erreurs['date_rdv'] = (
          "Le rendez-vous doit être dans le futur."
        )

    # Le médecin ne peut pas avoir deux rendez-vous
    # planifiés à la même date et à la même heure
    if (
      self.statut == 'PLANIFIE'
      and self.medecin_id
      and self.date_rdv
      and self.heure_rdv
    ):

      conflit = RendezVousDocteur.objects.filter(
        medecin_id=self.medecin_id,
        date_rdv=self.date_rdv,
        heure_rdv=self.heure_rdv,
        statut='PLANIFIE'
      ).exclude(pk=self.pk).exists()

      if conflit:
        erreurs['heure_rdv'] = (
          "Ce médecin a déjà un rendez-vous "
          "à cette date et à cette heure."
        )

    if erreurs:
      raise ValidationError(erreurs)

  # ------------------------------------------------
  # Aides pour les templates
  # ------------------------------------------------
  @property
  def est_aujourdhui(self):
    return self.date_rdv == date_du_jour()

  @property
  def est_en_retard(self):
    # Planifié, mais la date est déjà passée
    return (
      self.statut == 'PLANIFIE'
      and self.date_rdv < date_du_jour()
    )

  def __str__(self):
    return (
      f"{self.patient.noms} - "
      f"{self.date_rdv:%d/%m/%Y} à "
      f"{self.heure_rdv:%H:%M}"
    )

  class Meta:
    verbose_name = 'Rendez-vous docteur'
    verbose_name_plural = 'Rendez-vous docteur'

    ordering = [
      'date_rdv',
      'heure_rdv'
    ]

    indexes = [
      models.Index(fields=['date_rdv', 'statut']),
      models.Index(fields=['medecin', 'date_rdv']),
    ]