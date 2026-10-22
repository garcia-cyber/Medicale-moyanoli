from django import forms
from django.contrib.auth.models import User
from .models import *
from django.core.exceptions import ValidationError
from django.forms import inlineformset_factory
from datetime import date
from django.forms import modelformset_factory

# creation du formulaire d'authentification
# ==========================================
# ==========================================
class LoginForm(forms.Form):
    username = forms.CharField(max_length = 30 , widget = forms.TextInput(attrs={'class':'form-control'}))
    password = forms.CharField(max_length = 200 , widget = forms.PasswordInput(attrs={'class':'form-control'}))

# creation du formulaire Utilisateurs
# ===================================
# ===================================
class EmployeForm(forms.ModelForm):
    password = forms.CharField(
        max_length=200,
        widget=forms.PasswordInput(attrs={'class': 'form-control'}),
        label='Mot de passe utilisateur'
    )

    class Meta:
        model = User
        fields = ['username', 'email', 'password']
        widgets = {
            'username': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
        }
        labels = {
            'username': 'Nom utilisateur',
            'email': 'Email utilisateur',
        }

    # Vérification de l'username (doublon)
    def clean_username(self):
        username = self.cleaned_data.get('username')
        exists = User.objects.filter(username=username)

        if self.instance.pk:
            exists = exists.exclude(pk=self.instance.pk)

        if exists.exists():
            raise ValidationError("Ce nom d'utilisateur est déjà utilisé dans le système.")
        return username

    # Vérification de l'email (doublon)
    def clean_email(self):
        email = self.cleaned_data.get('email')
        if email: # On vérifie seulement si l'email est rempli
            exists = User.objects.filter(email=email)

            if self.instance.pk:
                exists = exists.exclude(pk=self.instance.pk)

            if exists.exists():
                raise ValidationError("Cette adresse email est déjà enregistrée.")
        return email

    # Pour hacher le mot de passe avant la sauvegarde
    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password"]) # Hachage sécurisé
        if commit:
            user.save()
        return user


# formulaire pour attribue role 
class FonctionForm(forms.ModelForm):
    class Meta:
        model = Fonction
        fields = ['fonctionKey']
        labels = {
            'fonctionKey': 'Rôle / Poste',
                    }
        widgets = {
            'fonctionKey': forms.Select(attrs={'class': 'form-control'}),
            
        }

class ModifierUserForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ['username', 'email']  # On ne garde QUE ce dont tu as besoin
        
    def __init__(self, *args, **kwargs):
        super(ModifierUserForm, self).__init__(*args, **kwargs)
        # On ajoute les classes Bootstrap pour garder ton beau design
        for field in self.fields:
            self.fields[field].widget.attrs.update({'class': 'form-control'})



class PrestationForm(forms.ModelForm):
    class Meta:
        model = Prestation
        fields = [
            'libelle',
            'code',
            'categorie',
            'prix',
            'valeur_normale',
            'duree_typique_minutes',
            'debit_sang_reference_ml_min',
            'debit_dialysat_reference_ml_min',
            'actif',
        ]

        widgets = {
            'libelle': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ex: Goutte Épaisse ou Hémodialyse 4h',
            }),
            'code': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ex: HD4H, DPJ, etc.',
            }),
            'categorie': forms.Select(attrs={
                'class': 'form-control',
                'id': 'id_categorie',
            }),
            'prix': forms.NumberInput(attrs={
                'class': 'form-control',
                'step': '0.01',
            }),
            'valeur_normale': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ex: 70-110 mg/dl ou Négatif',
                'id': 'id_valeur_normale',
            }),
            'duree_typique_minutes': forms.NumberInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ex: 240',
                'id': 'id_duree_typique_minutes',
            }),
            'debit_sang_reference_ml_min': forms.NumberInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ex: 300',
                'id': 'id_debit_sang_reference_ml_min',
            }),
            'debit_dialysat_reference_ml_min': forms.NumberInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ex: 500',
                'id': 'id_debit_dialysat_reference_ml_min',
            }),
            'actif': forms.CheckboxInput(attrs={
                'class': 'form-check-input',
            }),
        }

    def clean_libelle(self):
        """ Vérifie si une prestation avec ce libellé existe déjà (insensible à la casse) """
        libelle = self.cleaned_data.get('libelle')
        if Prestation.objects.filter(libelle__iexact=libelle).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("Cette prestation existe déjà dans votre catalogue.")
        return libelle

    def clean(self):
        cleaned_data = super().clean()
        categorie = cleaned_data.get('categorie')

        # --- Gestion LABO ---
        valeur_normale = cleaned_data.get('valeur_normale')
        if categorie != 'LABO':
            # On force à None si ce n'est pas LABO
            cleaned_data['valeur_normale'] = None

        # --- Gestion DIALYSE ---
        if categorie != 'DIALYSE':
            # On nettoie les champs spécifiques dialyse si ce n'est pas la catégorie DIALYSE
            cleaned_data['duree_typique_minutes'] = None
            cleaned_data['debit_sang_reference_ml_min'] = None
            cleaned_data['debit_dialysat_reference_ml_min'] = None

        return cleaned_data

#
#
# ==========================================================================================================================================
# 

class ConfigurationHopitalForm(forms.ModelForm):
    class Meta:
        model = ConfigurationHopital
        fields = ['taux_usd_en_cdf']
        widgets = {
            'taux_usd_en_cdf': forms.NumberInput(attrs={
                'class': 'form-control', 
                'placeholder': 'Ex: 2850.00'
            }),
        }

    def clean_taux_usd_en_cdf(self):
        taux = self.cleaned_data.get('taux_usd_en_cdf')
        if taux <= 0:
            raise forms.ValidationError("Le taux de change doit être supérieur à zéro.")
        return taux



class ServiceForm(forms.ModelForm):
    class Meta:
        model = Service
        fields = ['nom']
        widgets = {
            'nom': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ex: Gynécologie, Radiographie...'
            }),
        }

    def clean_nom(self):
        nom = self.cleaned_data.get('nom')
        # On vérifie si un service avec ce nom existe déjà (en ignorant la casse si tu veux)
        if Service.objects.filter(nom__iexact=nom).exists():
            raise forms.ValidationError("Ce service existe déjà dans le système.")
        return nom

class PatientForm(forms.ModelForm):
    class Meta:
        model = Patient
        # On exclut code_patient et created_by car ils sont gérés automatiquement dans le modèle
        fields = ['noms', 'sexe', 'age', 'adresse', 'telephone', 'service','profession','statut_p']
        
        widgets = {
            'noms': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Nom, Post-nom et Prénom'
            }),
            'sexe': forms.Select(attrs={
                'class': 'form-control'
            }),
            'age': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ex: 25 ans ou 8 mois'
            }),
            'telephone': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ex: +243...'
            }),
            'adresse': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 2,
                'placeholder': 'Adresse de résidence'
            }),
            'service': forms.Select(attrs={
                'class': 'form-control'
            }),
            'statut_p': forms.Select(attrs={
                            'class': 'form-control'
                        }),

            'profession': forms.TextInput(attrs={'class':'forms-control'})
        }

    def __init__(self, *args, **kwargs):
        super(PatientForm, self).__init__(*args, **kwargs)
        # Label par défaut pour la liste déroulante des services
        self.fields['service'].empty_label = "Sélectionner le service"

    def clean_telephone(self):
        telephone = self.cleaned_data.get('telephone')
        # Vérification si le téléphone existe déjà pour un autre patient
        # On exclut l'instance actuelle en cas de modification (self.instance.pk)
        if Patient.objects.filter(telephone=telephone).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("Ce numéro de téléphone est déjà attribué à un autre patient.")
        return telephone

    def clean_noms(self):
        noms = self.cleaned_data.get('noms')
        if len(noms) < 3:
            raise forms.ValidationError("Le nom complet est trop court.")
        return noms.upper() # On force le nom en majuscule pour l'uniformité

# 1. Formulaire principal de la Consultation
class ConsultationForm(forms.ModelForm):
    class Meta:
        model = Consultation
        fields = ['motif_consultation','antecedent', 'histoire_maladie', 'complement_d_anamnese','examen_physique', 'hypothese_diagnostique']
        widgets = {
            # On ajoute 'required': 'required' dans les attributs HTML
            'motif_consultation': forms.Textarea(attrs={
                'class': 'form-control', 
                'rows': 2, 
                'placeholder': 'Pourquoi le patient consulte ?',
                'required': 'required'
            }),
            'histoire_maladie': forms.Textarea(attrs={
                'class': 'form-control', 
                'rows': 3,
                'required': 'required'
            }),
            'complement_d_anamnese': forms.Textarea(attrs={
                'class': 'form-control', 
                'rows': 3,
                'required': 'required'
            }),


            'examen_physique': forms.Textarea(attrs={
                'class': 'form-control', 
                'rows': 3,
                'required': 'required'
            }),
            'hypothese_diagnostique': forms.Textarea(attrs={
                'class': 'form-control', 
                'rows': 2, 
                'placeholder': 'Votre diagnostic provisoire',
                'required': 'required'
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # On s'assure que TOUS les champs du formulaire sont obligatoires au niveau de Django
        for field_name in self.fields:
            self.fields[field_name].required = True


# ==================================================================================================
class DepenseForm(forms.ModelForm):
    class Meta:
        model = Depense
        # On ne met pas 'auteur' et 'date_depense' car ils sont gérés automatiquement
        fields = ['motif', 'description', 'montant', 'devise', 'beneficiaire']
        
        # Injection des classes Bootstrap pour le design
        widgets = {
            'motif': forms.Select(attrs={'class': 'form-control select'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Détails de la dépense...'}),
            'montant': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'Ex: 150'}),
            'devise': forms.Select(attrs={'class': 'form-control'}),
            'beneficiaire': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ex: Fournisseur Mazout ou Nom de l\'agent'}),
        }


# ==================================================================================================
class TypeChambreForm(forms.ModelForm):
    class Meta:
        model = TypeChambre
        fields = ['libelle', 'prix_nuitée'] # Vérifiez que le nom correspond exactement au modèle
        widgets = {
            'libelle': forms.TextInput(attrs={'class': 'form-control'}),
            'prix_nuitée': forms.NumberInput(attrs={'class': 'form-control'}),
        }

class ChambreForm(forms.ModelForm):
    class Meta:
        model = Chambre
        # On utilise uniquement les champs définis dans le modèle Chambre
        fields = ['nom', 'type_chambre', 'est_active']
        
        widgets = {
            'nom': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ex: Chambre 101'}),
            'type_chambre': forms.Select(attrs={'class': 'form-control'}),
            'est_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }
        labels = {
            'nom': 'Nom ou Numéro de la chambre',
            'type_chambre': 'Type de chambre',
            'est_active': 'Disponible pour hospitalisation',
        }

# apps/forms.py

class LitForm(forms.ModelForm):
    class Meta:
        model = Lit
        fields = ['chambre', 'nom_lit', 'est_occupe', 'est_actif']
        widgets = {
            'chambre': forms.Select(attrs={'class': 'form-control'}),
            'nom_lit': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ex: Lit A, Lit 01...'}),
            'est_occupe': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'est_actif': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }
        labels = {
            'chambre': 'Chambre associée',
            'nom_lit': 'Nom ou Numéro du Lit',
            'est_occupe': 'Déjà occupé ?',
            'est_actif': 'Opérationnel / Actif',
        }

    def clean(self):
        cleaned_data = super().clean()
        chambre = cleaned_data.get('chambre')
        nom_lit = cleaned_data.get('nom_lit')

        # Vérifier si un lit avec ce nom existe déjà dans CETTE chambre
        if chambre and nom_lit:
            # On cherche un lit avec le même nom dans la même chambre
            # On exclut le lit actuel (self.instance) pour permettre la modification sans erreur
            exists = Lit.objects.filter(chambre=chambre, nom_lit__iexact=nom_lit).exclude(pk=self.instance.pk)
            
            if exists.exists():
                raise ValidationError({
                    'nom_lit': f"Le '{nom_lit}' existe déjà dans la chambre {chambre}."
                })
        
        return cleaned_data




class OrdonnanceForm(forms.ModelForm):
    class Meta:
        model = Ordonnance
        fields = ['type_ordonnance', 'diagnostic', 'observation']

class MedicamentForm(forms.ModelForm):
    class Meta:
        model = Medicament
        # Assurez-vous que ces champs existent dans votre classe Medicament :
        fields = ['nom', 'posologie', 'duree']

# ===============================================================================
#
# 


class HospitalisationForm(forms.ModelForm):
    class Meta:
        model = Hospitalisation
        fields = ['patient', 'lit', 'date_entree', 'motif_admission']
        widgets = {
            'patient': forms.Select(attrs={'class': 'form-control select2'}), # 'select2' pour la recherche JS
            'lit': forms.Select(attrs={'class': 'form-control'}),
            'date_entree': forms.DateTimeInput(attrs={
                'class': 'form-control', 
                'type': 'datetime-local'
            }),
            'motif_admission': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        
        # 1. Filtrage Patient : Seulement ceux dont la fiche est payée
        # Assurez-vous que votre modèle Patient possède un champ 'fiche_payee'
        self.fields['patient'].queryset = Patient.objects.filter(fiche_payee=True)
        
        # 2. Filtrage Lit : Uniquement les lits libres et actifs
        self.fields['lit'].queryset = Lit.objects.filter(est_occupe=False, est_actif=True)
        
        # 3. Initialisation de la date par défaut
        self.fields['date_entree'].initial = timezone.now().strftime('%Y-%m-%dT%H:%M')

    def clean_patient(self):
        patient = self.cleaned_data.get('patient')
        # Sécurité supplémentaire : vérifier si le patient est déjà en cours d'hospitalisation
        if Hospitalisation.objects.filter(patient=patient, statut='EN_COURS').exists():
            raise forms.ValidationError(f"Le patient {patient.noms} est déjà hospitalisé actuellement.")
        return patient

    def clean_lit(self):
        lit = self.cleaned_data.get('lit')
        
        # Vérification en base pour éviter les accès concurrents
        qs = Hospitalisation.objects.filter(lit=lit, statut='EN_COURS')
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
            
        if qs.exists():
            raise forms.ValidationError(f"Le lit {lit.nom_lit} vient d'être réservé par un autre patient.")
        return lit


# =======================================================================
# formulaire entreprise add 
# =======================================================================

class EntrepriseForm(forms.ModelForm):
    class Meta:
        model = Entreprise
        fields = ['nom', 'contact_responsable']
        widgets = {
            'nom': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Nom de l\'entreprise'}),
            'contact_responsable': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Numéro de téléphone'}),
        }

    def clean_nom(self):
        nom = self.cleaned_data.get('nom')
        # On vérifie si une entreprise avec ce nom existe déjà (insensible à la casse)
        if Entreprise.objects.filter(nom__iexact=nom).exists():
            raise ValidationError(f"L'entreprise '{nom}' est déjà enregistrée dans le système.")
        return nom



# =============================================================================
# formulaire maternite 
class MaterniteForm(forms.ModelForm):
    class Meta:
        model = Maternite
        fields = ['terme_prevu', 'groupe_sanguin']
        widgets = {
            'terme_prevu': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'groupe_sanguin': forms.Select(attrs={'class': 'form-control'}),
        }

    def clean_terme_prevu(self):
        terme = self.cleaned_data.get('terme_prevu')
        # Optionnel : Empêcher une date passée
        if terme and terme < date.today():
            raise ValidationError("La date du terme ne peut pas être dans le passé.")
        return terme

    def clean(self):
        # Cette vérification nécessite de passer le 'patient' au formulaire
        # On le fera via le constructeur __init__
        cleaned_data = super().clean()
        patient = self.instance.patient if self.instance else None
        
        # Exemple : On bloque l'enregistrement si un dossier existe déjà 
        # pour la même date de terme (évite les saisies en double)
        if patient and Maternite.objects.filter(patient=patient, terme_prevu=cleaned_data.get('terme_prevu')).exists():
            raise ValidationError("Cette patiente possède déjà un dossier de maternité avec cette date de terme.")
        
        return cleaned_data



# ===============================================================================
#
#  

class ConsultationMaterniteForm(forms.ModelForm):
    class Meta:
        model = ConsultationMaternite
        exclude = ['dossier_maternite', 'effectue_par', 'date_consultation']
        widgets = {
            'notes': forms.Textarea(attrs={'rows': 3}),
        }



# ===============================================================================
#
#
class ProduitPharmacieForm(forms.ModelForm):
    class Meta:
        model = ProduitPharmacie
        fields = [
            'nom', 'forme', 'dosage', 'categorie', 
            'unites_par_carton', 'prix_achat_unitaire', 'prix_vente_unitaire'
        ]
        widgets = {
            'nom': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ex: Amoxicilline'}),
            'forme': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ex: Comprimé'}),
            'dosage': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ex: 500mg'}),
            'categorie': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ex: Antibiotique'}),
            'unites_par_carton': forms.NumberInput(attrs={'class': 'form-control'}),
            'prix_achat_unitaire': forms.NumberInput(attrs={'class': 'form-control'}),
            'prix_vente_unitaire': forms.NumberInput(attrs={'class': 'form-control'}),
        }

class LotPharmacieForm(forms.ModelForm):
    class Meta:
        model = LotPharmacie
        # Remplace 'quantite' par les nouveaux noms de champs
        fields = ['produit', 'numero_lot', 'quantite_initiale', 'date_peremption']
        widgets = {
            'produit': forms.Select(attrs={'class': 'form-control'}),
            'numero_lot': forms.TextInput(attrs={'class': 'form-control'}),
            'quantite_initiale': forms.NumberInput(attrs={'class': 'form-control'}),
            'date_peremption': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
        }


# ==========================================================================================
#
# 
class PatientForm(forms.ModelForm):

    class Meta:
        model = Patient

        fields = [
            'noms',
            'sexe',
            'age',
            'adresse',
            'telephone',
            'entreprise',
            'service',
            'profession',
            'statut_p',
        ]

        widgets = {
            'noms': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Nom complet du patient'
            }),

            'sexe': forms.Select(attrs={
                'class': 'form-select'
            }),

            'age': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Âge du patient'
            }),

            'adresse': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 2,
                'placeholder': 'Adresse du patient'
            }),

            'telephone': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Numéro de téléphone'
            }),

            'entreprise': forms.Select(attrs={
                'class': 'form-select'
            }),

            'service': forms.Select(attrs={
                'class': 'form-select'
            }),

            'profession': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Profession du patient'
            }),

            'statut_p': forms.Select(attrs={
                'class': 'form-select'
            }),
        }

        labels = {
            'noms': 'Nom complet',
            'sexe': 'Sexe',
            'age': 'Âge',
            'adresse': 'Adresse',
            'telephone': 'Téléphone',
            'entreprise': 'Entreprise',
            'service': 'Service',
            'profession': 'Profession',
            'statut_p': 'Statut du patient',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields['noms'].required = True
        self.fields['sexe'].required = True
        self.fields['age'].required = True
        self.fields['adresse'].required = True
        self.fields['telephone'].required = True
        self.fields['service'].required = True

        self.fields['entreprise'].required = False
        self.fields['profession'].required = False
        self.fields['statut_p'].required = False
# ======================================================================================================
class CampagnePatientForm(PatientForm):
    """
    Formulaire utilisé pour enregistrer
    un patient individuel dans une campagne.
    """

    class Meta(PatientForm.Meta):
        model = Patient
        fields = PatientForm.Meta.fields

# Formset utilisé pour enregistrer exactement deux patients
class CouplePatientFormSet(
    forms.BaseModelFormSet
):
    def clean(self):
        super().clean()

        if any(self.errors):
            return

        patients_valides = 0

        for form in self.forms:
            if form.cleaned_data and not form.cleaned_data.get('DELETE'):
                patients_valides += 1

        if patients_valides != 2:
            raise forms.ValidationError(
                "Vous devez enregistrer exactement "
                "deux patients pour un couple."
            )


CouplePatientFormSet = modelformset_factory(
    Patient,
    form=PatientForm,
    formset=CouplePatientFormSet,
    extra=2,
    min_num=2,
    max_num=2,
    validate_min=True,
    validate_max=True
)

  
# ===================================================================
#
#
class ClientExterneForm(forms.ModelForm):
    class Meta:
        model = ClientExterne
        fields = ['noms', 'sexe','poids','age','telephone','medecin_demandeur']
        widgets = {
            'noms': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Nom complet du client'}),
            'telephone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Numéro de téléphone'}),
            'age': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Age du client'}),
            'sexe' : forms.Select(attrs={'class': 'form-control'}),
            'poids' : forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'poids'}), 
            'medecin_demandeur': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'medecin demandeur'}),
        }



# =================================================================
#
#
class DemandeExamenForm(forms.ModelForm):
    class Meta:
        model = DemandeExamenExterne
        fields = ['prestations']
        widgets = {
            # Utilisation de 'selectmultiple' pour permettre de choisir plusieurs examens
            'prestations': forms.SelectMultiple(attrs={'class': 'form-control select2'}),
        }


# ============================================================
#
#

class OrdonnanceFormUrgence(forms.ModelForm):
    class Meta:
        model = Ordonnance
        fields = ['diagnostic', 'observation']  # ⚠️ pas de medicaments ici
        widgets = {
            'diagnostic': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'observation': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }


# =================================================================
#
class CategorieForm(forms.ModelForm):
    class Meta:
        model = CategorieEquipement
        fields = ['nom']
        widgets = {
            'nom' : forms.TextInput(attrs={'class': 'form-control'})
        }

    def clean_nom(self):
        nom = self.cleaned_data.get('nom')
        # Vérification insensible à la casse (ex: "Lit" = "lit")
        if CategorieEquipement.objects.filter(nom__iexact=nom).exists():
            raise forms.ValidationError(f"La catégorie '{nom}' existe déjà.")
        return nom 


# ====================================================================
#
class EquipementForm(forms.ModelForm):
    class Meta:
        model = Equipement
        fields = ['nom', 'numero_serie', 'categorie', 'etat', 'service', 'date_acquisition']
        widgets = {
            'nom': forms.TextInput(attrs={'class': 'form-control'}),
            'numero_serie': forms.TextInput(attrs={'class': 'form-control'}),
            'categorie': forms.Select(attrs={'class': 'form-control'}), # Menu déroulant auto
            'etat': forms.Select(attrs={'class': 'form-control'}),
            'service': forms.Select(attrs={'class': 'form-control'}),
            'date_acquisition': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
        }


# ========================================================================
#
class SigneVitalForm(forms.ModelForm):
    class Meta:
        model = SigneVital
        # On exclut les champs qui sont remplis automatiquement dans la vue
        exclude = ['patient', 'session', 'infirmier', 'date_prelevement', 'est_consulte']
        
        # Ajout de labels et de widgets pour le design
        widgets = {
            'temperature': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'Ex: 37.5'}),
            'poids': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'Ex: 70.0'}),
            'tension_arterielle': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ex: 120/80'}),
            'frequence_cardiaque': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'BPM'}),
            'frequence_respiratoire': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'RPM'}),
            'saturation_oxygene': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': '%'}),
        }
        labels = {
            'temperature': 'Température (°C)',
            'poids': 'Poids (kg)',
            'tension_arterielle': 'Tension Artérielle (mmHg)',
            'frequence_cardiaque': 'Fréquence Cardiaque (BPM)',
            'frequence_respiratoire': 'Fréquence Respiratoire (RPM)',
            'saturation_oxygene': 'Saturation Oxygène (%)',
        }


# ===============================================================================
# ARCHIVAGE 
#
class PatientArchiveForm(forms.ModelForm):
    class Meta:
        model = PatientArchive
        fields = ['pdf_file']  # On demande uniquement le fichier PDF scanné
        widgets = {
            'pdf_file': forms.FileInput(attrs={
                'class': 'form-control', 
                'accept': '.pdf' # Force l'utilisateur à ne choisir que des PDF
            }),
        }



# ======================================================================================
#
class PrescriptionDialyseForm(forms.ModelForm):
    patient_search = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "placeholder": "Rechercher un patient par nom..."
        })
    )

    class Meta:
        model = PrescriptionDialyse
        fields = [
            "patient",
            "nom_patient_externe",
            "sexe_patient_externe",
            "age_patient_externe",
            "telephone_patient_externe",
            "prestation",
            "date_debut",
            "date_fin",
            "frequence_par_semaine",
            "duree_seance_minutes",
            "objectif_poids_sec_kg",
            "statut",
            "remarques",
            "active",
        ]
        widgets = {
            "patient": forms.Select(attrs={"class": "form-control"}),
            "nom_patient_externe": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Nom du patient externe"
            }),
            "sexe_patient_externe": forms.Select(attrs={"class": "form-control"}),
            "age_patient_externe": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Âge"
            }),
            "telephone_patient_externe": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Téléphone"
            }),
            "prestation": forms.Select(attrs={"class": "form-control"}),
            "date_debut": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "date_fin": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "frequence_par_semaine": forms.NumberInput(attrs={"class": "form-control"}),
            "duree_seance_minutes": forms.NumberInput(attrs={"class": "form-control"}),
            "objectif_poids_sec_kg": forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
            "statut": forms.Select(attrs={"class": "form-control"}),
            "remarques": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
            "active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def __init__(self, *args, **kwargs):
        patient_queryset = kwargs.pop("patient_queryset", None)
        super().__init__(*args, **kwargs)

        if patient_queryset is not None:
            self.fields["patient"].queryset = patient_queryset

        self.fields["patient"].required = False
        self.fields["nom_patient_externe"].required = False
        self.fields["prestation"].required = True

        self.fields["patient"].empty_label = "Choisir un patient"
        # Texte explicite pour montrer que seules les prestations dialyse sont affichées
        self.fields["prestation"].empty_label = "Choisir une prestation de dialyse"

        # FILTRER PRESTATION : uniquement catégorie DIALYSE (et actives)
        self.fields["prestation"].queryset = (
            Prestation.objects
            .filter(categorie="DIALYSE", actif=True)
            .order_by("libelle")
        )

    def clean(self):
        cleaned_data = super().clean()
        patient = cleaned_data.get("patient")
        nom_externe = cleaned_data.get("nom_patient_externe")

        if not patient and not nom_externe:
            raise forms.ValidationError(
                "Vous devez renseigner soit un patient du système, soit un patient externe."
            )

        if patient and nom_externe:
            raise forms.ValidationError(
                "Choisissez soit un patient du système, soit un patient externe, pas les deux."
            )

        return cleaned_data
# ========================================================
class PaiementDialyseForm(forms.ModelForm):
    class Meta:
        model = Paiement
        fields = [
            'montant_verse',
            'montant_reduction',
            'devise',
        ]
        widgets = {
            'montant_verse': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'min': '0'}),
            'montant_reduction': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'min': '0'}),
            'devise': forms.Select(attrs={'class': 'form-control'}),
        }

    def clean_montant_verse(self):
        montant = self.cleaned_data.get('montant_verse') or Decimal('0.00')
        if montant <= 0:
            raise forms.ValidationError("Le montant versé doit être supérieur à zéro.")
        return montant

    def clean_montant_reduction(self):
        reduction = self.cleaned_data.get('montant_reduction') or Decimal('0.00')
        if reduction < 0:
            raise forms.ValidationError("La réduction ne peut pas être négative.")
        return reduction

# ============================================================================================================
#
#
class SeanceDialyseForm(forms.ModelForm):
    class Meta:
        model = SeanceDialyse
        fields = [
            "date_heure_debut",
            "date_heure_fin",
            "statut",
            "duree_prevue_minutes",
            "poids_cible_fin_seance_kg",
            "poids_avant_kg",
            "temperature_avant",
            "pouls_avant",
            "tension_avant",
            "machine",
            "filtre",
            "debit_sang_ml_min",
            "debit_dialysat_ml_min",
            "anticoagulant",
            "poids_apres_kg",
            "temperature_apres",
            "pouls_apres",
            "tension_apres",
            "uree_avant",
            "uree_apres",
            "creatinine_avant",
            "creatinine_apres",
            "facturee",
        ]
        widgets = {
            "date_heure_debut": forms.DateTimeInput(attrs={"class": "form-control", "type": "datetime-local"}),
            "date_heure_fin": forms.DateTimeInput(attrs={"class": "form-control", "type": "datetime-local"}),
            "statut": forms.Select(attrs={"class": "form-control"}),
            "duree_prevue_minutes": forms.NumberInput(attrs={"class": "form-control"}),
            "poids_cible_fin_seance_kg": forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
            "poids_avant_kg": forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
            "temperature_avant": forms.NumberInput(attrs={"class": "form-control", "step": "0.1"}),
            "pouls_avant": forms.NumberInput(attrs={"class": "form-control"}),
            "tension_avant": forms.TextInput(attrs={"class": "form-control"}),
            "machine": forms.TextInput(attrs={"class": "form-control"}),
            "filtre": forms.TextInput(attrs={"class": "form-control"}),
            "debit_sang_ml_min": forms.NumberInput(attrs={"class": "form-control"}),
            "debit_dialysat_ml_min": forms.NumberInput(attrs={"class": "form-control"}),
            "anticoagulant": forms.TextInput(attrs={"class": "form-control"}),
            "poids_apres_kg": forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
            "temperature_apres": forms.NumberInput(attrs={"class": "form-control", "step": "0.1"}),
            "pouls_apres": forms.NumberInput(attrs={"class": "form-control"}),
            "tension_apres": forms.TextInput(attrs={"class": "form-control"}),
            "uree_avant": forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
            "uree_apres": forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
            "creatinine_avant": forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
            "creatinine_apres": forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
            "facturee": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

# ==============================================================================================================
class ConsommationSeanceForm(forms.ModelForm):
    class Meta:
        model = ConsommationSeance
        fields = ["consommable", "quantite", "date_utilisation", "prestation"]
        widgets = {
            "consommable": forms.Select(attrs={"class": "form-control"}),
            "quantite": forms.NumberInput(attrs={"class": "form-control", "min": 1}),
            "date_utilisation": forms.DateTimeInput(attrs={"class": "form-control", "type": "datetime-local"}),
            "prestation": forms.Select(attrs={"class": "form-control"}),
        }

# ================================================================================================
class ConsommableDialyseForm(forms.ModelForm):
    class Meta:
        model = ConsommableDialyse
        fields = ["nom", "reference", "categorie", "actif"]
        labels = {
            "nom": "Nom du consommable",
            "reference": "Référence",
            "categorie": "Catégorie",
            "actif": "Actif",
        }
        widgets = {
            "nom": forms.TextInput(attrs={"class": "form-control", "placeholder": "Ex: Filtre HF15"}),
            "reference": forms.TextInput(attrs={"class": "form-control", "placeholder": "Référence"}),
            "categorie": forms.TextInput(attrs={"class": "form-control", "placeholder": "Ex: Filtres"}),
            "actif": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

# ================================================================================================================
class IncidentDialyseForm(forms.ModelForm):
    class Meta:
        model = IncidentDialyse
        fields = [
            "date_heure",
            "type_incident",
            "gravite",
            "description",
            "action_prise",
            "soignant",
        ]
        widgets = {
            "date_heure": forms.DateTimeInput(
                format="%Y-%m-%dT%H:%M",
                attrs={
                    "class": "form-control",
                    "type": "datetime-local",
                },
            ),
            "type_incident": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Ex: Hypotension",
                }
            ),
            "gravite": forms.Select(attrs={"class": "form-select"}),
            "description": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "placeholder": "Décrire brièvement l'incident",
                }
            ),
            "action_prise": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "placeholder": "Action prise",
                }
            ),
            "soignant": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Nom du soignant",
                }
            ),
        }

# =======================================================================================================
#
class CaisseEpargneForm(forms.ModelForm):
    class Meta:
        model = CaisseEpargne
        fields = ['paiement', 'objet', 'description', 'montant_epargne', 'devise']
        widgets = {
            'paiement': forms.Select(attrs={
                'class': 'form-control',
                'id': 'id_paiement'
            }),
            'objet': forms.Select(attrs={
                'class': 'form-control',
                'id': 'id_objet'
            }),
            'description': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'id': 'id_description'
            }),
            'montant_epargne': forms.NumberInput(attrs={
                'class': 'form-control',
                'step': '0.01',
                'min': '0.01',
                'id': 'id_montant',
                'placeholder': 'Ex: 40.00'
            }),
            'devise': forms.Select(attrs={
                'class': 'form-control',
                'id': 'id_devise'
            }),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['paiement'].required = False
        self.fields['paiement'].label = "Paiement lié (optionnel)"
        self.fields['objet'].label = "Objectif"
        self.fields['description'].required = False
        self.fields['montant_epargne'].label = "Montant à épargner"
        self.fields['devise'].label = "Devise"



# ===================================================================================================
class CampagneForm(forms.ModelForm):

    # Plusieurs examens ou prestations peuvent être sélectionnés
    prestations = forms.ModelMultipleChoiceField(
        queryset=Prestation.objects.none(),
        required=True,
        widget=forms.SelectMultiple(attrs={
            'class': 'form-select',
            'size': 10
        }),
        label='Examens et prestations inclus'
    )

    class Meta:
        model = Campagne

        fields = [
            'nom',
            'prestations',
            'prix_unitaire',
            'devise',
            'date_debut',
            'date_fin',
            'active',
        ]

        widgets = {
            'nom': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Nom de la campagne'
            }),

            'prix_unitaire': forms.NumberInput(attrs={
                'class': 'form-control',
                'placeholder': 'Prix forfaitaire total',
                'step': '0.01',
                'min': '0'
            }),

            'devise': forms.Select(attrs={
                'class': 'form-select'
            }),

            'date_debut': forms.DateInput(attrs={
                'class': 'form-control',
                'type': 'date'
            }),

            'date_fin': forms.DateInput(attrs={
                'class': 'form-control',
                'type': 'date'
            }),

            'active': forms.CheckboxInput(attrs={
                'class': 'form-check-input'
            }),
        }

        labels = {
            'nom': 'Nom de la campagne',
            'prix_unitaire': 'Prix forfaitaire total',
            'devise': 'Devise',
            'date_debut': 'Date de début',
            'date_fin': 'Date de fin',
            'active': 'Campagne active',
        }

        help_texts = {
            'prix_unitaire': (
                'Ce prix couvre tous les examens sélectionnés '
                'dans la campagne.'
            ),

            'date_fin': (
                'Laissez vide si la campagne reste ouverte.'
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Catégories autorisées dans une campagne
        categories_autorisees = [
            'LABO',
            'RADIO',
            'ECHO',
            'DIALYSE',
            'CHIR',
            'GYNECO',
        ]

        # Afficher uniquement les prestations actives
        # des catégories autorisées
        self.fields['prestations'].queryset = (
            Prestation.objects
            .filter(
                actif=True,
                categorie__in=categories_autorisees
            )
            .order_by(
                'categorie',
                'libelle'
            )
        )

    def clean_prestations(self):
        prestations = self.cleaned_data.get('prestations')

        if not prestations:
            raise forms.ValidationError(
                'Sélectionnez au moins un examen '
                'ou une prestation.'
            )

        return prestations

    def clean_prix_unitaire(self):
        prix = self.cleaned_data.get('prix_unitaire')

        if prix is None:
            raise forms.ValidationError(
                'Veuillez saisir le prix forfaitaire '
                'de la campagne.'
            )

        if prix < 0:
            raise forms.ValidationError(
                'Le prix forfaitaire ne peut pas être négatif.'
            )

        return prix

    def clean(self):
        cleaned_data = super().clean()

        date_debut = cleaned_data.get('date_debut')
        date_fin = cleaned_data.get('date_fin')

        if (
            date_debut
            and date_fin
            and date_fin < date_debut
        ):
            raise forms.ValidationError(
                'La date de fin doit être supérieure '
                'ou égale à la date de début.'
            )

        return cleaned_data




# --------------------------------------
# --------------------------------------
# --------------------------------------
#
#
# 



# ==========================================================
# FORMULAIRE : DONNER UN RENDEZ-VOUS
# ==========================================================

class RendezVousDocteurForm(forms.ModelForm):

  class Meta:
    model = RendezVousDocteur

    # Le patient et le médecin ne sont pas dans le formulaire :
    # la vue les remplit toute seule.
    fields = [
      'date_rdv',
      'heure_rdv',
      'motif',
      'notes',
    ]

    widgets = {
      'date_rdv': forms.DateInput(
        attrs={
          'type': 'date',
          'class': 'form-control',
        },
        format='%Y-%m-%d'
      ),
      'heure_rdv': forms.TimeInput(
        attrs={
          'type': 'time',
          'class': 'form-control',
        },
        format='%H:%M'
      ),
      'motif': forms.TextInput(
        attrs={
          'class': 'form-control',
          'placeholder': 'Ex : Contrôle après traitement',
        }
      ),
      'notes': forms.Textarea(
        attrs={
          'class': 'form-control',
          'rows': 3,
          'placeholder': 'Notes pour le patient ou pour le suivi (facultatif)',
        }
      ),
    }

  def __init__(self, *args, medecin=None, patient=None, consultation=None, **kwargs):
    super().__init__(*args, **kwargs)

    # ------------------------------------------------
    # On donne le médecin, le patient et la consultation
    # au rendez-vous AVANT la validation, pour que le
    # contrôle « même médecin, même heure » fonctionne.
    # ------------------------------------------------
    if medecin is not None:
      self.instance.medecin = medecin

    if patient is not None:
      self.instance.patient = patient

    if consultation is not None:
      self.instance.consultation = consultation

    # La date ne peut pas être choisie avant aujourd'hui
    self.fields['date_rdv'].widget.attrs['min'] = (
      date_du_jour().strftime('%Y-%m-%d')
    )

  # ------------------------------------------------
  # Contrôle simple : le motif ne doit pas être vide
  # ------------------------------------------------
  def clean_motif(self):

    motif = (self.cleaned_data.get('motif') or '').strip()

    if not motif:
      raise forms.ValidationError(
        "Veuillez indiquer le motif du rendez-vous."
      )

    return motif


# ==========================================================
# FORMULAIRE : CHANGER LE STATUT D'UN RENDEZ-VOUS
# (honoré, manqué, annulé)
# ==========================================================

class RendezVousStatutForm(forms.ModelForm):

  class Meta:
    model = RendezVousDocteur
    fields = ['statut']

    widgets = {
      'statut': forms.Select(
        attrs={'class': 'form-control'}
      ),
    }


# # ==========================================================
# # FORMULAIRE : CHANGER LE STATUT D'UN RENDEZ-VOUS
# # (honoré, manqué, annulé)
# # ==========================================================

# class RendezVousStatutForm(forms.ModelForm):

#   class Meta:
#     model = RendezVousDocteur
#     fields = ['statut']

#     widgets = {
#       'statut': forms.Select(
#         attrs={'class': 'form-control'}
#       ),
#     }