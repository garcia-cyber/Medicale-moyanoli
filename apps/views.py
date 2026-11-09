from django.shortcuts import render , redirect , get_object_or_404
from .forms import *
from .models import *
from django.contrib.auth import authenticate , login as auth_login , logout ,update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib.auth.forms import SetPasswordForm ,UserChangeForm
from django.contrib import messages
from django.db.models import Q , Sum ,Prefetch , Count , ExpressionWrapper ,  Max,OuterRef, Subquery , F , Value ,DecimalField, FloatField ,IntegerField ,Exists
from decimal import Decimal , ROUND_HALF_UP , InvalidOperation
import pytz
from datetime import timedelta , date  , datetime
from django.db import transaction 
from django.conf import settings
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
from django.db.models.functions import Coalesce , Length ,TruncDay, TruncWeek, TruncMonth
import json
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.utils import timezone
from django.urls import reverse 

from .models import RendezVousDocteur, date_du_jour
from .forms import RendezVousDocteurForm, RendezVousStatutForm



# Create your views here.


# 1
# ======================================================================================
# PAGE D'ACCUEIL
# ======================================================================================
def home(request):
    return render(request , "front-end/index.html") 

# 2
# =====================================================================
# CONNEXION DANS LE SYSTEME
# =====================================================================
def login(request):
    # Si l'utilisateur est déjà connecté, on le redirige directement
    if request.user.is_authenticated:
         return redirect('dashboard')
 
    msg = None
    if request.method == 'POST':
        form = LoginForm(request.POST)
        if form.is_valid():
            username = form.cleaned_data.get('username')
            password = form.cleaned_data.get('password')

            user = authenticate(request, username=username, password=password)
            
            if user is not None:
                if user.is_active:
                    auth_login(request, user)
                    return redirect('dashboard')
                else:
                    msg = "Votre compte est désactivé."
            else:
                msg = "Identifiants invalides. Veuillez réessayer. 🤞"
    else:
        form = LoginForm()

    # Note : On passe 'form' tel quel. Si c'est un POST invalide, 
    # il contiendra les erreurs et les données saisies.
    return render(request, 'back-end/login.html', {'form': form, 'msg': msg})

# 3
# ==========================================================================
# DECONNEXION
# ==========================================================================
def deco(request):
    logout(request)
    return redirect('login')

# 4
# ==========================================================================
# DASHBOARD
# ==========================================================================
@login_required
def dashboard(request):
    if not request.user.is_authenticated:
        return redirect('login')

    # Rôle
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else 'visiteur'
    
    aujourdhui = timezone.now().date()
    
    # 1. Statistiques Globales
    context = {
        'fonctionKey': fonctionKey,
        'total_utilisateurs': User.objects.count(),
        'total_entreprises': Entreprise.objects.count(),
        'total_patients': Patient.objects.count(),
        
        # 2. Finance
        'recettes_jour': Paiement.objects.filter(date_paiement__date=aujourdhui).aggregate(
            usd=Sum('montant_verse', filter=Q(devise='USD')),
            cdf=Sum('montant_verse', filter=Q(devise='CDF'))
        ), 
        'depenses_jour': Depense.objects.filter(date_depense__date=aujourdhui).aggregate(
            usd=Sum('montant', filter=Q(devise='USD')),
            cdf=Sum('montant', filter=Q(devise='CDF'))
        ),
        
        # 3. Activité Médicale
        'consultations_jour': Consultation.objects.filter(date_creation__date=aujourdhui).count(),
        'hospitalisations_en_cours': Hospitalisation.objects.filter(statut='EN_COURS').count(),
        'bloc_en_cours': BlocOperatoire.objects.filter(statut='EN_COURS').count(),
        'accouchements_jour': CompteRenduAccouchement.objects.filter(date_creation__date=aujourdhui).count(),
        
        # 4. Pharmacie : Alertes stocks (ex: produits avec stock < 5)
        'alerte_rupture_stock': ProduitPharmacie.objects.filter(stock_initial__lt=5).count(),
    }

    return render(request, 'back-end/index.html', context)
# 5
# ===========================================================================
# AJOUTER UTILISATEURS
# ===========================================================================
@login_required
def employeAdd(request):
    msg = None
    
    if request.method == 'POST':
        form = EmployeForm(request.POST, request.FILES) # Ajout de request.FILES si le formulaire contient des images/fichiers
        if form.is_valid():
            user = form.save(commit=False)
            user.set_password(form.cleaned_data['password'])
            user.save()
            
            # Message de succès
            msg = "Employé enregistré avec succès !"
            
            # Optionnel mais recommandé : Rediriger ou réinitialiser le formulaire pour éviter les doubles soumissions si on rafraîchit la page
            form = EmployeForm() 
    else:
        # Le formulaire vide n'est créé QUE si la méthode est GET
        form = EmployeForm()

    # Vérification de la fonction de l'utilisateur connecté
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role else None

    context = {
        'fonctionKey': fonctionKey, 
        'form': form, 
        'msg': msg
    }
    return render(request, 'back-end/employeAdd.html', context)

# 6
# ============================================================================
# LISTE DES UTILISATEURS ENREGISTRE
# ============================================================================
@login_required
def employeRead(request):

    # verification de la fonction
    role = Fonction.objects.filter(userKey = request.user).first()
    fonctionKey = role.fonctionKey.roleName if role else None

    # listes des utilisateurs
    lst_user = User.objects.all()
    context = {
        'fonctionKey' : fonctionKey ,
        'lst_user'    : lst_user ,
    }
    return render(request , 'back-end/employeRead.html' , context)

# 7 
# ============================================================================
# ATTRIBUE POSTE OU ROLE
# ============================================================================
@login_required
def attribuer_fonction(request, user_id):
    employe = get_object_or_404(User, id=user_id)
    msg = None

    if request.method == 'POST':
        form = FonctionForm(request.POST)
        if form.is_valid():
            fonction_instance = form.save(commit=False) # Changé le nom pour éviter les confusions
            fonction_instance.userKey = employe 
            fonction_instance.save()
            return redirect('employeRead') 
    else:
        form = FonctionForm()

    # Vérification de la fonction de l'utilisateur connecté
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role else None

    context = {
        'form': form,
        'employe': employe,
        'msg': msg, 
        'fonctionKey': fonctionKey # On passe la clé de fonction pour ton sidebar/droits
    }
    # J'ai retiré 'fonction': fonction qui causait l'erreur
    return render(request, 'back-end/employePoste.html', context)
# 8
# =================================================================================
#
# =================================================================================
@login_required
def liste_employe_poste(request):
    # Pour ton menu (récupère le rôle de l'utilisateur connecté)
    role_user = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role_user.fonctionKey.roleName if role_user else None

    # On récupère la liste de tous les employés ayant une fonction
    # select_related permet d'éviter les requêtes répétitives en base de données
    liste_postes = Fonction.objects.all().select_related('userKey', 'fonctionKey')

    context = {
        'liste_postes': liste_postes,
        'fonctionKey': fonctionKey,
    }
    return render(request, 'back-end/liste_fonctions.html', context)


# 9
# =================================================================================
# SUPPRIMER POSTE
# =================================================================================
@login_required
def supprimer_poste(request, fonction_id):
    # Supprime l'attribution du poste
    poste = get_object_or_404(Fonction, id=fonction_id)
    poste.delete()
    return redirect('liste_employe_poste')

# 10
# =================================================================================
# CHANGEMENT DU MOT DE PASSE SANS CONNAITRE LE MOT DE PASSE  
# =================================================================================
@login_required
def force_reinitialiser_pass(request, user_id):
    # On récupère l'utilisateur cible (soit soi-même, soit un employé par un admin)
    u = get_object_or_404(User, id=user_id)
    
    if request.method == 'POST':
        # On passe l'utilisateur au formulaire
        form = SetPasswordForm(user=u, data=request.POST)
        if form.is_valid():
            user = form.save()
            # Important : évite de déconnecter l'utilisateur si c'est son propre compte
            update_session_auth_hash(request, user)
            messages.success(request, f"Le mot de passe de {u.username} a été mis à jour.")
            return redirect('employeRead')
    else:
        form = SetPasswordForm(user=u)

    # verification de la fonction
    role = Fonction.objects.filter(userKey = request.user).first()
    fonctionKey = role.fonctionKey.roleName if role else None

    return render(request, 'back-end/reinitialiser_pass.html', {
        'form': form,
        'u': u ,
        'fonctionKey' : fonctionKey
    })
# 11
# ==================================================================================================
# MODIFICATION USER 
# ==================================================================================================
@login_required
def modifier_utilisateur(request, user_id):
    u = get_object_or_404(User, id=user_id)
    
    if request.method == 'POST':
        # On lie le formulaire à l'utilisateur existant (instance=u)
        form = ModifierUserForm(request.POST, instance=u)
        if form.is_valid():
            form.save()
            messages.success(request, "Profil mis à jour avec succès !")
            return redirect('employeRead')
    else:
        # Affiche le formulaire pré-rempli avec username et email uniquement
        form = ModifierUserForm(instance=u)

    # verification de la fonction
    role = Fonction.objects.filter(userKey = request.user).first()
    fonctionKey = role.fonctionKey.roleName if role else None

    return render(request, 'back-end/modifier_user.html', {
        'form': form,
        'u': u ,
        'fonctionKey': fonctionKey
    }) 

# 12
# ==================================================================================================
# PRESTATION ET LISTE DES PRESTATIONS 
# ==================================================================================================
@login_required
def gestion_prestations(request):
    # 1. Gestion de la recherche (Query)
    query = request.GET.get('q')
    if query:
        prestations_list = Prestation.objects.filter(
            Q(libelle__icontains=query) |
            Q(code__icontains=query) |
            Q(categorie__icontains=query)
        ).order_by('libelle')
    else:
        prestations_list = Prestation.objects.all().order_by('libelle')

    # 2. Récupération du taux de change
    config = ConfigurationHopital.objects.first()
    # Si config.taux_usd_en_cdf est un DecimalField, c'est déjà un Decimal
    # Sinon, on le convertit proprement
    if config and config.taux_usd_en_cdf is not None:
        taux = Decimal(str(config.taux_usd_en_cdf))
    else:
        taux = Decimal('2500.00')

    # 3. Pagination (10 éléments par page)
    paginator = Paginator(prestations_list, 10)
    page_number = request.GET.get('page')
    prestations_obj = paginator.get_page(page_number)

    # 4. Calcul du prix en CDF pour les éléments de la page actuelle
    for item in prestations_obj:
        # item.prix est un Decimal, taux aussi maintenant
        item.prix_cdf = item.prix * taux

    # 5. Gestion de l'ajout (POST)
    if request.method == 'POST':
        form = PrestationForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "La prestation a été ajoutée avec succès.")
            return redirect('gestion_prestations')
    else:
        form = PrestationForm()

    # 6. Gestion du rôle utilisateur
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None

    # 7. Catégories pour les selects
    categories_list = Prestation._meta.get_field('categorie').choices

    context = {
        'prestations': prestations_obj,
        'form': form,
        'taux': taux,
        'fonctionKey': fonctionKey,
        'categories_list': categories_list,
    }
    return render(request, 'back-end/prestation/list_prestation.html', context)
#
# =================================================================================================================
# Mofdification de la prestation
# =================================================================================================================
@login_required
def modifier_prestation(request, **kwargs):
    # Récupérer l'ID peu importe le nom du paramètre
    id = kwargs.get('id') or kwargs.get('pk')
    
    prestation = Prestation.objects.get(id=id)
    
    if request.method == 'POST':
        form = PrestationForm(request.POST, instance=prestation)
        if form.is_valid():
            form.save()
            messages.success(request, "La prestation a été modifiée avec succès.")
            return redirect('gestion_prestations')
    else:
        form = PrestationForm(instance=prestation)
    
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None
    
    categories_list = Prestation._meta.get_field('categorie').choices
    
    context = {
        'form': form,
        'prestation': prestation,
        'fonctionKey': fonctionKey,
        'categories_list': categories_list,
    }
    return render(request, 'back-end/prestation/modifier_prestation.html', context)
# 13
# ==================================================================================================
#  VUE CONFIGURATION TAUX (Modification unique) ---
# ==================================================================================================
@login_required
def modifier_taux(request):
    # On récupère le premier (et unique) objet, ou on en crée un s'il n'existe pas
    config, created = ConfigurationHopital.objects.get_or_create(id=1)
    
    if request.method == 'POST':
        form = ConfigurationHopitalForm(request.POST, instance=config)
        if form.is_valid():
            form.save()
            messages.success(request, f"Le taux de change a été mis à jour : 1 USD = {config.taux_usd_en_cdf} CDF")
            return redirect('modifier_taux')
    else:
        form = ConfigurationHopitalForm(instance=config)

    # verification de la fonction
    role = Fonction.objects.filter(userKey = request.user).first()
    fonctionKey = role.fonctionKey.roleName if role else None

    return render(request, 'back-end/prestation/config_taux.html', {'form': form, 'config': config ,'fonctionKey':fonctionKey})



# 15
# ==================================================================================================
#  ENREGISTREMENT DES SERVICES
# ==================================================================================================
@login_required
def gestion_services(request):
    """Affiche la liste et gère l'ajout de nouveaux services"""
    services = Service.objects.all().order_by('-date_creation')
    
    if request.method == 'POST':
        form = ServiceForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, f"Service '{form.cleaned_data['nom']}' ajouté avec succès.")
            return redirect('gestion_services')
    else:
        form = ServiceForm()

    # verification de la fonction
    role = Fonction.objects.filter(userKey = request.user).first()
    fonctionKey = role.fonctionKey.roleName if role else None

    return render(request, 'back-end/service/gestion_services.html', {
        'services': services,
        'form': form ,
        'fonctionKey': fonctionKey
    })

# 16
# ==================================================================================================
#  MODIFICATION DES SERVICES
# ==================================================================================================

@login_required
def modifier_service(request, pk):
    """Modifie un service existant"""
    service = get_object_or_404(Service, pk=pk)
    
    if request.method == 'POST':
        form = ServiceForm(request.POST, instance=service)
        if form.is_valid():
            form.save()
            messages.success(request, "Service mis à jour avec succès.")
            return redirect('gestion_services')
    else:
        form = ServiceForm(instance=service)
    
    # verification de la fonction
    role = Fonction.objects.filter(userKey = request.user).first()
    fonctionKey = role.fonctionKey.roleName if role else None

    return render(request, 'back-end/service/modifier_service.html', {
        'form': form,
        'service': service ,
        'fonctionKey' : fonctionKey
    })


# 17
# ==================================================================================================
#  ENREGISTREMENT DES PATIENT(E)S 
# ==================================================================================================
@login_required
def enregistrement_patient(request):
    # Optimisation : On charge les patients pour le tableau.
    patients = Patient.objects.select_related('entreprise', 'created_by').all().order_by('-date_creation')
    
    if request.method == 'POST':
        form = PatientForm(request.POST)
        if form.is_valid():
            try:
                patient = form.save(commit=False)
                patient.created_by = request.user
                
                # Logique métier : Forcer le type si entreprise présente
                if patient.entreprise:
                    patient.type_patient = 'CONVENTIONNE'
                
                patient.save()
                
                # --- LOGIQUE NOUVEAU vs ANCIEN ---
                if patient.statut_p == 'NOUVEAU':
                    # Nouveau patient : Redirection vers le paiement de la fiche
                    messages.success(request, f"Patient {patient.noms} enregistré avec succès. Direction paiement...")
                    return redirect('payer_fiche', patient_id=patient.id)
                else:
                    # Ancien patient : Reste sur la page avec message de succès
                    messages.success(request, f"Ancien patient {patient.noms} enregistré avec succès.")
                    # return redirect('enregistrement_patient')  # ou redirect(request.path)
                    return redirect('saisir_signes', patient_id=patient.id)
            
            except Exception as e:
                messages.error(request, f"Erreur lors de l'enregistrement : {str(e)}")
    else:
        form = PatientForm()

    # Gestion du rôle pour le menu et les accès
    role_obj = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role_obj.fonctionKey.roleName if (role_obj and role_obj.fonctionKey) else "Invité"

    return render(request, 'back-end/patient/enregistrement_patient.html', {
        'patients': patients,
        'form': form,
        'fonctionKey': fonctionKey
    })

#
# =============================================================================================================================
# =============================================================================================================================
#
@login_required
def creer_campagne(request):

    # ==========================================================
    # GESTION DU RÔLE
    # ==========================================================

    role_obj = Fonction.objects.filter(
        userKey=request.user
    ).first()

    fonctionKey = (
        role_obj.fonctionKey.roleName
        if role_obj and role_obj.fonctionKey
        else 'Invité'
    )

    # ==========================================================
    # TRAITEMENT DU FORMULAIRE
    # ==========================================================

    if request.method == 'POST':

        form = CampagneForm(
            request.POST
        )

        if form.is_valid():

            try:

                with transaction.atomic():

                    # Création de la campagne
                    campagne = form.save(
                        commit=False
                    )

                    campagne.created_by = request.user
                    campagne.save()

                    # Prestations sélectionnées dans le formulaire
                    prestations = form.cleaned_data.get(
                        'prestations',
                        []
                    )

                    relations = []

                    for index, prestation in enumerate(
                        prestations,
                        start=1
                    ):

                        prix_reference = (
                            prestation.prix
                            or Decimal('0.00')
                        )

                        relations.append(
                            CampagnePrestation(
                                campagne=campagne,
                                prestation=prestation,
                                prix_reference=prix_reference,
                                ordre=index,
                                obligatoire=True,
                                actif=True
                            )
                        )

                    # Création des relations
                    if relations:

                        CampagnePrestation.objects.bulk_create(
                            relations
                        )

                messages.success(
                    request,
                    f"La campagne « {campagne.nom} » "
                    f"a été créée avec succès avec "
                    f"{len(prestations)} prestation(s)."
                )

                return redirect(
                    'liste_campagnes'
                )

            except Exception as error:

                messages.error(
                    request,
                    "Erreur lors de la création de la campagne : "
                    f"{error}"
                )

    else:

        form = CampagneForm()

    # ==========================================================
    # PRESTATIONS DISPONIBLES POUR JAVASCRIPT
    # ==========================================================

    prestations_disponibles = (
        form.fields['prestations'].queryset
    )

    # ==========================================================
    # AFFICHAGE
    # ==========================================================

    return render(
        request,
        'back-end/campagne/creer_campagne.html',
        {
            'form': form,
            'prestations_disponibles': (
                prestations_disponibles
            ),
            'titre_page': 'Créer une campagne',
            'bouton': 'Enregistrer',
            'fonctionKey': fonctionKey,
        }
    )
#
# =========================================================================
# liste de campagne
# =========================================================================

@login_required
def liste_campagnes(request):

    campagnes = (
        Campagne.objects
        .select_related(
            'created_by'
        )
        .prefetch_related(
            Prefetch(
                'campagne_prestations',
                queryset=(
                    CampagnePrestation.objects
                    .filter(actif=True)
                    .select_related(
                        'prestation'
                    )
                    .order_by(
                        'ordre',
                        'prestation__libelle'
                    )
                ),
                to_attr='examens_campagne'
            )
        )
        .order_by(
            '-date_debut',
            '-id'
        )
    )

    role_obj = Fonction.objects.filter(
        userKey=request.user
    ).first()

    fonctionKey = (
        role_obj.fonctionKey.roleName
        if role_obj and role_obj.fonctionKey
        else 'Invité'
    )

    return render(
        request,
        'back-end/campagne/liste_campagnes.html',
        {
            'campagnes': campagnes,
            'fonctionKey': fonctionKey,
        }
    )

# =====================================================================================
# detail de campagne
# =====================================================================================
@login_required
def detail_campagne(request, campagne_id):
    campagne = get_object_or_404(
        Campagne.objects.prefetch_related(
            'campagne_prestations__prestation'
        ),
        id=campagne_id
    )

    examens = (
        campagne.campagne_prestations
        .filter(actif=True)
        .select_related('prestation')
        .order_by(
            'ordre',
            'prestation__libelle'
        )
    )

    role_obj = Fonction.objects.filter(
            userKey=request.user
        ).first()
    
    fonctionKey = (
            role_obj.fonctionKey.roleName
            if role_obj and role_obj.fonctionKey
            else 'Invité'
        )

    return render(
        request,
        'back-end/campagne/detail_campagne.html',
        {
            'campagne': campagne,
            'examens': examens,
            'fonctionKey': fonctionKey
        }
    )


# ================================================================================
# modifier campagne

@login_required
def modifier_campagne(request, campagne_id):

    campagne = get_object_or_404(
        Campagne,
        id=campagne_id
    )

    if request.method == 'POST':

        form = CampagneForm(
            request.POST,
            instance=campagne
        )

        if form.is_valid():

            with transaction.atomic():

                # On conserve l'auteur initial.
                # Le champ created_by n'est jamais modifié ici.
                campagne_modifiee = form.save(
                    commit=False
                )

                campagne_modifiee.created_by = (
                    campagne.created_by
                )

                campagne_modifiee.save()

                # Récupération des prestations choisies
                prestations_selectionnees = (
                    form.cleaned_data.get(
                        'prestations',
                        []
                    )
                )

                # Désactivation des anciennes prestations
                CampagnePrestation.objects.filter(
                    campagne=campagne_modifiee,
                    actif=True
                ).update(
                    actif=False
                )

                # Activation ou création des nouvelles prestations
                for ordre, prestation in enumerate(
                    prestations_selectionnees,
                    start=1
                ):

                    relation, created = (
                        CampagnePrestation.objects.get_or_create(
                            campagne=campagne_modifiee,
                            prestation=prestation,
                            defaults={
                                'ordre': ordre,
                                'actif': True,
                            }
                        )
                    )

                    if not created:
                        relation.ordre = ordre
                        relation.actif = True
                        relation.save(
                            update_fields=[
                                'ordre',
                                'actif',
                            ]
                        )

            messages.success(
                request,
                f"La campagne « {campagne_modifiee.nom} » "
                f"a été modifiée avec succès."
            )

            return redirect(
                'liste_campagnes'
            )

    else:

        form = CampagneForm(
            instance=campagne
        )

    # Prestations déjà liées à la campagne
    prestations_selectionnees = (
        CampagnePrestation.objects
        .filter(
            campagne=campagne,
            actif=True
        )
        .select_related(
            'prestation'
        )
        .order_by(
            'ordre',
            'prestation__libelle'
        )
    )

    # Récupération du rôle de l'utilisateur connecté
    role_obj = Fonction.objects.filter(
        userKey=request.user
    ).first()

    fonctionKey = (
        role_obj.fonctionKey.roleName
        if role_obj and role_obj.fonctionKey
        else 'Invité'
    )

    return render(
        request,
        'back-end/campagne/modifier_campagne.html',
        {
            'form': form,
            'campagne': campagne,
            'titre_page': 'Modifier la campagne',
            'bouton': 'Modifier',
            'fonctionKey': fonctionKey,

            # Toutes les prestations utilisables
            'prestations_disponibles': (
                form.fields['prestations'].queryset
            ),

            # Prestations déjà liées à cette campagne
            'prestations_selectionnees': (
                prestations_selectionnees
            ),
        }
    )
# ========================================================================================================
# ENREGISTREMENT DE COUPLE POUR CAMPAGNE 
# ========================================================================================================

@login_required
def enregistrer_couple(request, campagne_id):
    from .forms import CouplePatientFormSet
    campagne = get_object_or_404(
        Campagne,
        id=campagne_id,
        active=True
    )

    if request.method == 'POST':
        formset = CouplePatientFormSet(
            request.POST,
            queryset=Patient.objects.none()
        )

        if formset.is_valid():
            try:
                with transaction.atomic():

                    couple = Couple.objects.create(
                        campagne=campagne,
                        created_by=request.user
                    )

                    patients = []

                    for index, form in enumerate(formset):
                        patient = form.save(commit=False)

                        patient.created_by = request.user
                        patient.couple = couple

                        if index == 0:
                            patient.position_couple = 'PERSONNE_1'
                        else:
                            patient.position_couple = 'PERSONNE_2'

                        if patient.entreprise:
                            patient.type_patient = 'CONVENTIONNE'

                        patient.save()
                        patients.append(patient)

                    if len(patients) != 2:
                        raise ValueError(
                            "Un couple doit contenir exactement "
                            "deux patients."
                        )

                messages.success(
                    request,
                    "Les deux patients ont été enregistrés "
                    "avec succès."
                )

                return redirect(
                    'liste_campagnes'
                )

            except Exception as e:
                messages.error(
                    request,
                    f"Erreur lors de l'enregistrement : {str(e)}"
                )

    else:
        formset = CouplePatientFormSet(
            queryset=Patient.objects.none()
        )

    role_obj = Fonction.objects.filter(
        userKey=request.user
    ).first()

    fonctionKey = (
        role_obj.fonctionKey.roleName
        if role_obj and role_obj.fonctionKey
        else "Invité"
    )

    return render(
        request,
        'back-end/campagne/enregistrer_couple.html',
        {
            'formset': formset,
            'campagne': campagne,
            'fonctionKey': fonctionKey,
        }
    )
# ===============================================================================================================================
# 
@login_required
def enregistrer_patient_campagne(
    request,
    campagne_id
):

    campagne = get_object_or_404(
        Campagne,
        id=campagne_id,
        active=True
    )

    if request.method == 'POST':

        form = CampagnePatientForm(
            request.POST
        )

        if form.is_valid():

            try:

                with transaction.atomic():

                    patient = form.save(
                        commit=False
                    )

                    patient.created_by = request.user

                    # LIGNE INDISPENSABLE
                    # Liaison directe entre le patient
                    # et la campagne
                    patient.campagne = campagne

                    # Patient individuel :
                    # aucune relation avec un couple
                    patient.couple = None
                    patient.position_couple = None

                    if patient.entreprise:
                        patient.type_patient = (
                            'CONVENTIONNE'
                        )

                    patient.save()

                messages.success(
                    request,
                    f"Le patient « {patient.noms} » "
                    f"a été enregistré avec succès "
                    f"dans la campagne "
                    f"« {campagne.nom} »."
                )

                return redirect(
                    'liste_campagnes'
                )

            except Exception as error:

                messages.error(
                    request,
                    "Erreur lors de l'enregistrement du patient : "
                    f"{error}"
                )

    else:

        form = CampagnePatientForm()

    role_obj = Fonction.objects.filter(
        userKey=request.user
    ).first()

    fonctionKey = (
        role_obj.fonctionKey.roleName
        if role_obj and role_obj.fonctionKey
        else 'Invité'
    )

    return render(
        request,
        'back-end/campagne/enregistrer_patient_campagne.html',
        {
            'form': form,
            'campagne': campagne,
            'fonctionKey': fonctionKey,
            'titre_page': 'Enregistrer un patient',
            'bouton': 'Enregistrer le patient',
        }
    )

# =============================================================================================================================
# liste de personne par campagne
# ============================================================================================================================
@login_required
def patients_campagne(request, campagne_id):
    import unicodedata

    campagne = get_object_or_404(
        Campagne,
        id=campagne_id
    )

    recherche = request.GET.get(
        'q',
        ''
    ).strip()

    patients_queryset = (
        Patient.objects
        .filter(
            Q(campagne_id=campagne.id)
            | Q(couple__campagne_id=campagne.id)
        )
        .select_related(
            'campagne',
            'couple',
            'service',
            'entreprise'
        )
        .order_by(
            'couple_id',
            'position_couple',
            'noms'
        )
        .distinct()
    )

    if recherche:

        patients_queryset = patients_queryset.filter(
            Q(noms__icontains=recherche)
            | Q(code_patient__icontains=recherche)
            | Q(telephone__icontains=recherche)
            | Q(adresse__icontains=recherche)
        )

    paginator = Paginator(
        patients_queryset,
        10
    )

    page_number = request.GET.get(
        'page'
    )

    patients = paginator.get_page(
        page_number
    )

    role_obj = Fonction.objects.filter(
        userKey=request.user
    ).first()

    fonctionKey = (
        role_obj.fonctionKey.roleName
        if role_obj and role_obj.fonctionKey
        else 'Invité'
    )

    # Normalisation du nom du rôle :
    # Réceptionniste devient receptionniste
    # Administrateur devient administrateur
    role_normalise = unicodedata.normalize(
        'NFKD',
        fonctionKey
    ).encode(
        'ascii',
        'ignore'
    ).decode(
        'ascii'
    ).strip().lower()

    roles_autorises_paiement = [
        'receptionniste',
        'reception',
        'admin',
        'administrateur',
        'administrateur systeme',
    ]

    peut_payer = (
        role_normalise
        in roles_autorises_paiement
    )

    print(
        'Fonction actuelle :',
        repr(fonctionKey)
    )

    print(
        'Fonction normalisée :',
        repr(role_normalise)
    )

    print(
        'Peut effectuer un paiement :',
        peut_payer
    )

    return render(
        request,
        'back-end/campagne/patient_campagne.html',
        {
            'campagne': campagne,
            'patients': patients,
            'recherche': recherche,
            'fonctionKey': fonctionKey,
            'peut_payer': peut_payer,
        }
    )
#
# ============================================================================================================================
# PAIEMENT DE LA CAMPAGNE
# ============================================================================================================================
@login_required
def paiement_campagne(
    request,
    campagne_id,
    patient_id=None,
    couple_id=None
):
    from decimal import Decimal, InvalidOperation
    import unicodedata

    campagne = get_object_or_404(
        Campagne,
        id=campagne_id,
        active=True
    )

    patient = None
    couple = None
    type_paiement = None
    beneficiaire = None

    # ==========================================================
    # VÉRIFICATION DU RÔLE
    # ==========================================================

    role_obj = Fonction.objects.filter(
        userKey=request.user
    ).first()

    fonctionKey = (
        role_obj.fonctionKey.roleName
        if role_obj and role_obj.fonctionKey
        else 'Invité'
    )

    role_normalise = unicodedata.normalize(
        'NFKD',
        fonctionKey
    ).encode(
        'ascii',
        'ignore'
    ).decode(
        'ascii'
    ).strip().lower()

    roles_autorises = [
        'receptionniste',
        'reception',
        'admin',
        'administrateur',
        'administrateur systeme',
    ]

    if role_normalise not in roles_autorises:

        messages.error(
            request,
            "Vous n'êtes pas autorisé à enregistrer "
            "un paiement."
        )

        return redirect(
            'liste_campagnes'
        )

    # ==========================================================
    # IDENTIFICATION DU BÉNÉFICIAIRE
    # ==========================================================

    if patient_id:

        patient = get_object_or_404(
            Patient,
            id=patient_id,
            campagne=campagne,
            couple__isnull=True
        )

        type_paiement = 'PATIENT'
        beneficiaire = patient.noms

    elif couple_id:

        couple = get_object_or_404(
            Couple,
            id=couple_id,
            campagne=campagne
        )

        type_paiement = 'COUPLE'
        beneficiaire = f'Couple #{couple.id}'

    else:

        messages.error(
            request,
            "Aucun patient ou couple n'a été sélectionné "
            "pour le paiement."
        )

        return redirect(
            'liste_campagnes'
        )

    # ==========================================================
    # CALCUL DU MONTANT DÉJÀ PAYÉ
    # ==========================================================

    paiement_reference = Paiement(
        patient=patient,
        couple=couple,
        campagne=campagne,
        service='CAMPAGNE',
        montant_verse=Decimal('0.00'),
        montant_reduction=Decimal('0.00'),
        devise=campagne.devise,
        caissier=request.user
    )

    total_deja_paye = (
        paiement_reference
        .total_deja_paye_campagne()
    )

    montant_campagne = (
        campagne.prix_forfait
    )

    reste_a_payer = max(
        Decimal('0.00'),
        montant_campagne - total_deja_paye
    )

    # ==========================================================
    # TRAITEMENT DU PAIEMENT
    # ==========================================================

    if request.method == 'POST':

        montant_verse_brut = request.POST.get(
            'montant_verse',
            ''
        ).strip()

        montant_reduction_brut = request.POST.get(
            'montant_reduction',
            '0'
        ).strip()

        devise = request.POST.get(
            'devise',
            campagne.devise
        ).strip().upper()

        erreurs = []

        # Vérification de la devise
        if devise not in ['USD', 'CDF']:

            erreurs.append(
                "La devise sélectionnée est invalide."
            )

        # Conversion du montant vers Decimal
        try:

            montant_verse = Decimal(
                montant_verse_brut.replace(
                    ',',
                    '.'
                )
            )

        except (
            InvalidOperation,
            ValueError
        ):

            montant_verse = Decimal('0.00')

            erreurs.append(
                "Veuillez saisir un montant valide."
            )

        # Conversion de la réduction
        try:

            montant_reduction = Decimal(
                montant_reduction_brut.replace(
                    ',',
                    '.'
                )
            )

        except (
            InvalidOperation,
            ValueError
        ):

            montant_reduction = Decimal('0.00')

            erreurs.append(
                "Veuillez saisir une réduction valide."
            )

        if montant_verse < Decimal('0.00'):

            erreurs.append(
                "Le montant versé ne peut pas être négatif."
            )

        if montant_reduction < Decimal('0.00'):

            erreurs.append(
                "La réduction ne peut pas être négative."
            )

        if (
            montant_verse == Decimal('0.00')
            and montant_reduction == Decimal('0.00')
        ):

            erreurs.append(
                "Veuillez saisir un montant versé "
                "ou une réduction."
            )

        # Création temporaire du paiement
        # afin d'effectuer les calculs en devise
        paiement = Paiement(
            patient=patient,
            couple=couple,
            campagne=campagne,
            service='CAMPAGNE',
            montant_verse=montant_verse,
            montant_reduction=montant_reduction,
            devise=devise,
            caissier=request.user
        )

        try:

            montant_actuel = (
                paiement.montant_actuel_campagne()
            )

        except Exception as error:

            montant_actuel = Decimal('0.00')

            erreurs.append(
                f"Erreur de conversion monétaire : {error}"
            )

        total_apres_paiement = (
            total_deja_paye
            + montant_actuel
        )

        if total_apres_paiement > montant_campagne:

            reste_autorise = max(
                Decimal('0.00'),
                montant_campagne - total_deja_paye
            )

            erreurs.append(
                "Le montant saisi dépasse le reste à payer. "
                f"Montant maximum autorisé : "
                f"{reste_autorise} {campagne.devise}."
            )

        if erreurs:

            for erreur in erreurs:

                messages.error(
                    request,
                    erreur
                )

        else:

            try:

                with transaction.atomic():

                    paiement.full_clean()
                    paiement.save()

                messages.success(
                    request,
                    f"Paiement enregistré avec succès "
                    f"pour {beneficiaire}."
                )

                return redirect(
                    'patients_campagne',
                    campagne_id=campagne.id
                )

            except Exception as error:

                messages.error(
                    request,
                    "Erreur lors de l'enregistrement du paiement : "
                    f"{error}"
                )

    # ==========================================================
    # RECALCUL APRÈS ERREUR
    # ==========================================================

    reste_a_payer = max(
        Decimal('0.00'),
        montant_campagne - total_deja_paye
    )

    # ==========================================================
    # AFFICHAGE DE LA PAGE
    # ==========================================================

    return render(
        request,
        'back-end/campagne/paiement_campagne.html',
        {
            'campagne': campagne,
            'patient': patient,
            'couple': couple,
            'type_paiement': type_paiement,
            'beneficiaire': beneficiaire,
            'montant': montant_campagne,
            'montant_campagne': montant_campagne,
            'total_deja_paye': total_deja_paye,
            'reste_a_payer': reste_a_payer,
            'devise_campagne': campagne.devise,
            'devise': campagne.devise,
            'fonctionKey': fonctionKey,
            'peut_payer': True,
        }
    )

#
#
# ============================================================================================================================
# LISTE DE PAIEMENT CAMPAGNE 
# ============================================================================================================================
@login_required
def liste_paiements_campagnes(request):

    recherche = request.GET.get(
        'q',
        ''
    ).strip()

    paiements_queryset = (
        Paiement.objects
        .filter(
            service='CAMPAGNE'
        )
        .select_related(
            'patient',
            'couple',
            'campagne',
            'caissier',
        )
        .order_by(
            '-date_paiement',
            '-id'
        )
    )

    if recherche:

        paiements_queryset = (
            paiements_queryset
            .filter(
                Q(patient__noms__icontains=recherche)
                | Q(patient__code_patient__icontains=recherche)
                | Q(campagne__nom__icontains=recherche)
                | Q(couple__id__icontains=recherche)
                | Q(caissier__username__icontains=recherche)
            )
        )

    statut = request.GET.get(
        'statut',
        ''
    ).strip()

    if statut == 'PAYE':

        paiements_queryset = (
            paiements_queryset
            .filter(
                reste_a_payer__lte=0
            )
        )

    elif statut == 'PARTIEL':

        paiements_queryset = (
            paiements_queryset
            .filter(
                reste_a_payer__gt=0
            )
        )

    paginator = Paginator(
        paiements_queryset,
        10
    )

    page_number = request.GET.get(
        'page'
    )

    paiements = paginator.get_page(
        page_number
    )

    # Récupération des factures associées
    paiement_ids = [
        paiement.id
        for paiement in paiements
    ]

    factures = (
        Facture.objects
        .filter(
            paiement_id__in=paiement_ids
        )
    )

    factures_par_paiement = {
        facture.paiement_id: facture
        for facture in factures
    }

    # Ajout de la facture directement sur chaque paiement
    for paiement in paiements:

        paiement.facture_obj = (
            factures_par_paiement.get(
                paiement.id
            )
        )

    role_obj = Fonction.objects.filter(
        userKey=request.user
    ).first()

    fonctionKey = (
        role_obj.fonctionKey.roleName
        if role_obj and role_obj.fonctionKey
        else 'Invité'
    )

    return render(
        request,
        'back-end/campagne/liste_paiements_campagnes.html',
        {
            'paiements': paiements,
            'recherche': recherche,
            'statut': statut,
            'fonctionKey': fonctionKey,
        }
    )

#
# ============================================================================================================================
#
# ============================================================================================================================
@login_required
def imprimer_paiements_campagne(
    request,
    campagne_id
):

    campagne = get_object_or_404(
        Campagne,
        id=campagne_id
    )

    paiements = (
        Paiement.objects
        .filter(
            service='CAMPAGNE',
            campagne_id=campagne_id
        )
        .select_related(
            'patient',
            'couple',
            'campagne',
            'caissier',
        )
        .order_by(
            '-date_paiement',
            '-id'
        )
    )

    paiement_ids = list(
        paiements.values_list(
            'id',
            flat=True
        )
    )

    factures = (
        Facture.objects
        .filter(
            paiement_id__in=paiement_ids
        )
    )

    factures_par_paiement = {
        facture.paiement_id: facture
        for facture in factures
    }

    for paiement in paiements:

        paiement.facture_obj = (
            factures_par_paiement.get(
                paiement.id
            )
        )

    return render(
        request,
        'back-end/campagne/impression_paiements_campagne.html',
        {
            'campagne': campagne,
            'paiements': paiements,
        }
    )

# ============================================================================================================================
# liste 
# ============================================================================================================================
@login_required
def technicien_liste_campagnes(request):

    # ==========================================================
    # RÉCUPÉRATION DU RÔLE
    # ==========================================================

    role_obj = Fonction.objects.filter(
        userKey=request.user
    ).first()

    fonctionKey = (
        role_obj.fonctionKey.roleName
        if role_obj and role_obj.fonctionKey
        else 'Invité'
    )

    # ==========================================================
    # CAMPAGNES ACTIVES AVEC PRESTATIONS
    # ==========================================================

    campagnes = (
        Campagne.objects
        .filter(
            active=True,
            campagne_prestations__actif=True
        )
        .distinct()
        .order_by(
            '-id'
        )
    )

    campagnes_data = []

    for campagne in campagnes:

        # ======================================================
        # PAIEMENTS DE LA CAMPAGNE
        # ======================================================

        paiements_campagne = (
            Paiement.objects
            .filter(
                campagne=campagne,
                service='CAMPAGNE',
                montant_verse__gt=0
            )
        )

        # ======================================================
        # PATIENTS INDIVIDUELS AYANT PAYÉ
        # ======================================================

        patients_directs_ids = (
            paiements_campagne
            .filter(
                patient__isnull=False
            )
            .values_list(
                'patient_id',
                flat=True
            )
            .distinct()
        )

        nombre_patients_directs = (
            Patient.objects
            .filter(
                id__in=patients_directs_ids
            )
            .count()
        )

        # ======================================================
        # COUPLES AYANT PAYÉ
        # ======================================================

        couples_payants_ids = (
            paiements_campagne
            .filter(
                couple__isnull=False
            )
            .values_list(
                'couple_id',
                flat=True
            )
            .distinct()
        )

        # ======================================================
        # PATIENTS APPARTENANT AUX COUPLES PAYANTS
        # ======================================================

        nombre_patients_couples = (
            Patient.objects
            .filter(
                couple_id__in=couples_payants_ids,
                campagne=campagne
            )
            .count()
        )

        nombre_patients = (
            nombre_patients_directs
            + nombre_patients_couples
        )

        # ======================================================
        # NOMBRE D'EXAMENS DE LA CAMPAGNE
        # ======================================================

        nombre_examens = (
            CampagnePrestation.objects
            .filter(
                campagne=campagne,
                actif=True
            )
            .count()
        )

        campagnes_data.append(
            {
                'campagne': campagne,
                'nombre_patients': nombre_patients,
                'nombre_examens': nombre_examens,
                'nombre_couples': len(
                    couples_payants_ids
                ),
            }
        )

    # ==========================================================
    # AFFICHAGE
    # ==========================================================

    return render(
        request,
        'back-end/technique/listes_campagne.html',
        {
            'campagnes_data': campagnes_data,
            'fonctionKey': fonctionKey,
        }
    )
# =============================================================================================================================
# technique 
# =============================================================================================================================
@login_required
def technicien_examens_campagne(
    request,
    campagne_id
):

    # ==========================================================
    # RÉCUPÉRATION DU RÔLE
    # ==========================================================

    role_obj = Fonction.objects.filter(
        userKey=request.user
    ).first()

    fonctionKey = (
        role_obj.fonctionKey.roleName
        if role_obj and role_obj.fonctionKey
        else 'Invité'
    )

    campagne = get_object_or_404(
        Campagne,
        id=campagne_id
    )

    campagne_prestations = (
        CampagnePrestation.objects
        .filter(
            campagne=campagne,
            actif=True
        )
        .select_related(
            'prestation'
        )
        .order_by(
            'ordre',
            'prestation__libelle'
        )
    )

    patients_ids = (
        Paiement.objects
        .filter(
            campagne=campagne,
            service='CAMPAGNE',
            montant_verse__gt=0,
            patient__isnull=False
        )
        .values_list(
            'patient_id',
            flat=True
        )
        .distinct()
    )

    patients = []

    from .models import Patient

    patients_queryset = (
        Patient.objects
        .filter(
            id__in=patients_ids
        )
        .order_by(
            'noms'
        )
    )

    for patient in patients_queryset:

        resultats = []

        for campagne_prestation in campagne_prestations:

            resultat, created = (
                ResultatCampagne.objects
                .get_or_create(
                    patient=patient,
                    campagne=campagne,
                    campagne_prestation=campagne_prestation,
                    defaults={
                        'statut': (
                            ResultatCampagne.STATUT_EN_ATTENTE
                        )
                    }
                )
            )

            resultats.append(
                resultat
            )

        patients.append(
            {
                'patient': patient,
                'resultats': resultats,
            }
        )

    return render(
        request,
        'back-end/technique/examens_campagne.html',
        {
            'campagne': campagne,
            'campagne_prestations': campagne_prestations,
            'patients': patients,
            'fonctionKey': fonctionKey,
        }
    )

# ============================================================================================================================
# 
@login_required
def technicien_saisir_resultat(
    request,
    resultat_id
):

    # ==========================================================
    # RÉCUPÉRATION DU RÔLE
    # ==========================================================

    role_obj = Fonction.objects.filter(
        userKey=request.user
    ).first()

    fonctionKey = (
        role_obj.fonctionKey.roleName
        if role_obj and role_obj.fonctionKey
        else 'Invité'
    )

    resultat = get_object_or_404(
        ResultatCampagne.objects.select_related(
            'patient',
            'campagne',
            'campagne_prestation',
            'campagne_prestation__prestation',
        ),
        id=resultat_id
    )

    if request.method == 'POST':

        resultat.resultat = request.POST.get(
            'resultat',
            ''
        ).strip()

        resultat.unite = request.POST.get(
            'unite',
            ''
        ).strip()

        resultat.observation = request.POST.get(
            'observation',
            ''
        ).strip()

        echantillon_conforme = (
            request.POST.get(
                'echantillon_conforme'
            )
            == 'on'
        )

        resultat.echantillon_conforme = (
            echantillon_conforme
        )

        resultat.resultat_critique = (
            request.POST.get(
                'resultat_critique'
            )
            == 'on'
        )

        resultat.statut = (
            ResultatCampagne.STATUT_TERMINE
        )

        resultat.technicien = request.user

        resultat.date_saisie = timezone.now()

        resultat.save()

        messages.success(
            request,
            'Le résultat a été enregistré avec succès.'
        )

        return redirect(
            'technicien_examens_campagne',
            campagne_id=resultat.campagne_id
        )

    return render(
        request,
        'back-end/technique/saisir_resultat_campagne.html',
        {
            'resultat': resultat,
            'fonctionKey': fonctionKey,
        }
    )
# =============================================================================================================================
#
@login_required
def technicien_valider_resultat(
    request,
    resultat_id
):

    # ==========================================================
    # RÉCUPÉRATION DU RÔLE
    # ==========================================================

    role_obj = Fonction.objects.filter(
        userKey=request.user
    ).first()

    fonctionKey = (
        role_obj.fonctionKey.roleName
        if role_obj and role_obj.fonctionKey
        else 'Invité'
    )

    role_normalise = (
        fonctionKey
        .strip()
        .lower()
    )

    roles_autorises = [
        'radiologue',
        'admin',
        'echographe',
        'laborantin',
    ]

    if role_normalise not in roles_autorises:

        messages.error(
            request,
            "Vous n'êtes pas autorisé à valider un résultat."
        )

        return redirect(
            'technicien_examens_campagne',
            campagne_id=(
                ResultatCampagne.objects
                .get(id=resultat_id)
                .campagne_id
            )
        )

    # ==========================================================
    # RÉCUPÉRATION DU RÉSULTAT
    # ==========================================================

    resultat = get_object_or_404(
        ResultatCampagne,
        id=resultat_id
    )

    # ==========================================================
    # VÉRIFICATION DU RÉSULTAT
    # ==========================================================

    if not resultat.resultat:

        messages.error(
            request,
            'Impossible de valider un résultat vide.'
        )

        return redirect(
            'technicien_examens_campagne',
            campagne_id=resultat.campagne_id
        )

    # ==========================================================
    # VALIDATION
    # ==========================================================

    resultat.statut = (
        ResultatCampagne.STATUT_VALIDE
    )

    resultat.valide_par = request.user
    resultat.date_validation = timezone.now()

    resultat.save(
        update_fields=[
            'statut',
            'valide_par',
            'date_validation',
        ]
    )

    messages.success(
        request,
        'Le résultat a été validé avec succès.'
    )

    return redirect(
        'technicien_examens_campagne',
        campagne_id=resultat.campagne_id
    )


# ****************************************************************************************************************************************
# ****************************************************************************************************************************************
@login_required
def medecin_resultats_campagne(request):

    # ==========================================================
    # RÉCUPÉRATION DU RÔLE
    # ==========================================================

    role_obj = Fonction.objects.filter(
        userKey=request.user
    ).first()

    fonctionKey = (
        role_obj.fonctionKey.roleName
        if role_obj and role_obj.fonctionKey
        else 'Invité'
    )

    # ==========================================================
    # RÉSULTATS VALIDÉS PAR LE TECHNICIEN
    # ==========================================================

    resultats_queryset = (
        ResultatCampagne.objects
        .filter(
            statut=ResultatCampagne.STATUT_VALIDE
        )
        .select_related(
            'patient',
            'campagne',
            'campagne_prestation',
            'campagne_prestation__prestation',
            'technicien',
            'valide_par',
        )
        .order_by(
            '-date_validation',
            '-id'
        )
    )

    # ==========================================================
    # REGROUPEMENT PAR CAMPAGNE ET PATIENT
    # ==========================================================

    historiques_dict = {}

    for resultat in resultats_queryset:

        cle = (
            resultat.campagne_id,
            resultat.patient_id
        )

        if cle not in historiques_dict:

            historiques_dict[cle] = {
                'campagne': resultat.campagne,
                'patient': resultat.patient,
                'resultats': [],
                'nombre_resultats': 0,
                'date_dernier_resultat': (
                    resultat.date_validation
                ),
            }

        historiques_dict[cle]['resultats'].append(
            resultat
        )

        historiques_dict[cle]['nombre_resultats'] += 1

    historiques = list(
        historiques_dict.values()
    )

    return render(
        request,
        'back-end/technique/resultats_campagne.html',
        {
            'historiques': historiques,
            'fonctionKey': fonctionKey,
        }
    )

# *****************************************************************************************************************************
@login_required
def medecin_consultation_campagne(
    request,
    campagne_id,
    patient_id
):

    # ==========================================================
    # RÉCUPÉRATION DU RÔLE
    # ==========================================================

    role_obj = Fonction.objects.filter(
        userKey=request.user
    ).first()

    fonctionKey = (
        role_obj.fonctionKey.roleName
        if role_obj and role_obj.fonctionKey
        else 'Invité'
    )

    # ==========================================================
    # RÉCUPÉRATION DE LA CAMPAGNE
    # ==========================================================

    campagne = get_object_or_404(
        Campagne,
        id=campagne_id,
        active=True
    )

    # ==========================================================
    # RÉCUPÉRATION DU PATIENT
    # ==========================================================

    patient = get_object_or_404(
        Patient,
        id=patient_id,
        campagne=campagne
    )

    # ==========================================================
    # RÉSULTATS VALIDÉS
    # ==========================================================

    resultats = (
        ResultatCampagne.objects
        .filter(
            campagne=campagne,
            patient=patient,
            statut=ResultatCampagne.STATUT_VALIDE
        )
        .select_related(
            'campagne_prestation',
            'campagne_prestation__prestation',
            'technicien',
            'valide_par',
        )
        .order_by(
            'campagne_prestation__ordre',
            'campagne_prestation__prestation__libelle'
        )
    )

    # ==========================================================
    # CONSULTATION EXISTANTE OU NOUVELLE
    # ==========================================================

    consultation, created = (
        ConsultationCampagne.objects
        .get_or_create(
            patient=patient,
            campagne=campagne,
            defaults={
                'medecin': request.user,
            }
        )
    )

    # ==========================================================
    # ENREGISTREMENT
    # ==========================================================

    if request.method == 'POST':

        consultation.observation = request.POST.get(
            'observation',
            ''
        ).strip()

        consultation.diagnostic = request.POST.get(
            'diagnostic',
            ''
        ).strip()

        consultation.medicaments = request.POST.get(
            'medicaments',
            ''
        ).strip()

        consultation.note = request.POST.get(
            'note',
            ''
        ).strip()

        consultation.medecin = request.user

        consultation.save()

        messages.success(
            request,
            'La consultation de campagne a été enregistrée.'
        )

        return redirect(
            'medecin_resultats_campagne'
        )

    return render(
        request,
        'back-end/campagne/consultation_campagne.html',
        {
            'campagne': campagne,
            'patient': patient,
            'resultats': resultats,
            'consultation': consultation,
            'fonctionKey': fonctionKey,
        }
    )
# ****************************************************************************************************************************
# imprimer consultation du medecin
@login_required
def imprimer_consultation_campagne(
    request,
    consultation_id
):

    # ==========================================================
    # RÉCUPÉRATION DU RÔLE
    # ==========================================================

    role_obj = Fonction.objects.filter(
        userKey=request.user
    ).first()

    fonctionKey = (
        role_obj.fonctionKey.roleName
        if role_obj and role_obj.fonctionKey
        else 'Invité'
    )

    # ==========================================================
    # RÉCUPÉRATION DE LA CONSULTATION
    # ==========================================================

    consultation = get_object_or_404(
        ConsultationCampagne.objects.select_related(
            'patient',
            'campagne',
            'medecin',
        ),
        id=consultation_id
    )

    # ==========================================================
    # RÉSULTATS VALIDÉS DE LA CAMPAGNE
    # ==========================================================

    resultats = (
        ResultatCampagne.objects
        .filter(
            patient=consultation.patient,
            campagne=consultation.campagne,
            statut=ResultatCampagne.STATUT_VALIDE
        )
        .select_related(
            'campagne_prestation',
            'campagne_prestation__prestation',
            'technicien',
            'valide_par',
        )
        .order_by(
            'campagne_prestation__ordre',
            'campagne_prestation__prestation__libelle'
        )
    )

    # ==========================================================
    # AFFICHAGE DE LA PAGE D'IMPRESSION
    # ==========================================================

    return render(
        request,
        'back-end/campagne/impression_consultation_campagne.html',
        {
            'consultation': consultation,
            'resultats': resultats,
            'fonctionKey': fonctionKey,
        }
    )

# ****************************************************************************************************************************
# ****************************************************************************************************************************
# statitisque de campagne 
@login_required
def statistiques_campagnes(request):

    role_obj = Fonction.objects.filter(
        userKey=request.user
    ).first()

    fonctionKey = (
        role_obj.fonctionKey.roleName
        if role_obj and role_obj.fonctionKey
        else 'Invité'
    )

    statistiques_data = (
        calculer_statistiques_campagnes(
            request
        )
    )

    statistiques_data['fonctionKey'] = (
        fonctionKey
    )

    return render(
        request,
        'back-end/campagne/statistiques_campagnes.html',
        statistiques_data
    )

#
#
# 





#
#
#

def calculer_statistiques_campagnes(request):
    from decimal import Decimal
    from io import BytesIO

    from django.contrib.auth.decorators import login_required
    from django.http import HttpResponse
    from django.shortcuts import render
    from django.utils import timezone

    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_LEFT
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import mm

    date_debut = request.GET.get(
        'date_debut',
        ''
    ).strip()

    date_fin = request.GET.get(
        'date_fin',
        ''
    ).strip()

    annee = request.GET.get(
        'annee',
        ''
    ).strip()

    mois = request.GET.get(
        'mois',
        ''
    ).strip()

    paiements_queryset = (
        Paiement.objects
        .filter(
            service='CAMPAGNE'
        )
        .select_related(
            'campagne',
            'patient',
            'couple',
        )
        .order_by(
            '-date_paiement'
        )
    )

    if date_debut:

        paiements_queryset = (
            paiements_queryset
            .filter(
                date_paiement__date__gte=date_debut
            )
        )

    if date_fin:

        paiements_queryset = (
            paiements_queryset
            .filter(
                date_paiement__date__lte=date_fin
            )
        )

    if annee:

        paiements_queryset = (
            paiements_queryset
            .filter(
                date_paiement__year=annee
            )
        )

    if mois:

        paiements_queryset = (
            paiements_queryset
            .filter(
                date_paiement__month=mois
            )
        )

    total_encaisse_usd = Decimal('0.00')
    total_reductions_usd = Decimal('0.00')
    total_valeur_usd = Decimal('0.00')
    total_paiements = 0
    total_patients = 0
    total_couples = 0

    statistiques = []

    campagnes = (
        Campagne.objects
        .all()
        .order_by(
            '-id'
        )
    )

    for campagne in campagnes:

        paiements_campagne = (
            paiements_queryset
            .filter(
                campagne=campagne
            )
        )

        total_encaisse = Decimal('0.00')
        total_reduction = Decimal('0.00')
        total_valeur = Decimal('0.00')

        patients_directs_ids = set()
        couples_payants_ids = set()

        nombre_paiements = 0

        for paiement in paiements_campagne:

            nombre_paiements += 1

            montant_verse_usd = (
                Paiement.convertir_montant(
                    paiement.montant_verse,
                    paiement.devise,
                    'USD'
                )
            )

            montant_reduction_usd = (
                Paiement.convertir_montant(
                    paiement.montant_reduction,
                    paiement.devise,
                    'USD'
                )
            )

            total_encaisse += montant_verse_usd
            total_reduction += montant_reduction_usd

            total_valeur += (
                montant_verse_usd
                + montant_reduction_usd
            )

            if paiement.patient_id:

                patients_directs_ids.add(
                    paiement.patient_id
                )

            if paiement.couple_id:

                couples_payants_ids.add(
                    paiement.couple_id
                )

        patients_couples_ids = set(
            Patient.objects
            .filter(
                campagne=campagne,
                couple_id__in=couples_payants_ids
            )
            .values_list(
                'id',
                flat=True
            )
        )

        patients_ids = (
            patients_directs_ids
            | patients_couples_ids
        )

        nombre_patients = len(
            patients_ids
        )

        total_encaisse_usd += total_encaisse
        total_reductions_usd += total_reduction
        total_valeur_usd += total_valeur
        total_paiements += nombre_paiements
        total_patients += nombre_patients
        total_couples += len(
            couples_payants_ids
        )

        if nombre_paiements > 0:

            statistiques.append(
                {
                    'campagne': campagne,
                    'nombre_patients': nombre_patients,
                    'nombre_couples': len(
                        couples_payants_ids
                    ),
                    'nombre_paiements': nombre_paiements,
                    'total_encaisse': total_encaisse,
                    'total_reduction': total_reduction,
                    'total_valeur': total_valeur,
                    'devise_analyse': 'USD',
                }
            )

    statistiques = sorted(
        statistiques,
        key=lambda item: item['total_encaisse'],
        reverse=True
    )

    meilleure_campagne = (
        statistiques[0]
        if statistiques
        else None
    )

    annees_disponibles = [
        date_obj.year
        for date_obj in (
            Paiement.objects
            .filter(
                service='CAMPAGNE'
            )
            .dates(
                'date_paiement',
                'year',
                order='DESC'
            )
        )
    ]

    mois_choices = [
        ('1', 'Janvier'),
        ('2', 'Février'),
        ('3', 'Mars'),
        ('4', 'Avril'),
        ('5', 'Mai'),
        ('6', 'Juin'),
        ('7', 'Juillet'),
        ('8', 'Août'),
        ('9', 'Septembre'),
        ('10', 'Octobre'),
        ('11', 'Novembre'),
        ('12', 'Décembre'),
    ]

    return {
        'statistiques': statistiques,
        'meilleure_campagne': meilleure_campagne,
        'total_encaisse_usd': total_encaisse_usd,
        'total_reductions_usd': total_reductions_usd,
        'total_valeur_usd': total_valeur_usd,
        'total_paiements': total_paiements,
        'total_patients': total_patients,
        'total_couples': total_couples,
        'date_debut': date_debut,
        'date_fin': date_fin,
        'annee': annee,
        'mois': mois,
        'annees_disponibles': annees_disponibles,
        'mois_choices': mois_choices,
    }
# =============================================================================================================================
# =============================================================================================================================
# =============================================================================================================================
#

# 18
# ==================================================================================================
#  LISTE DES PATIENT(E)S 
# ==================================================================================================
@login_required
def liste_patients(request):
    query = request.GET.get('search')
    
    # On récupère tous les patients et on pré-charge les données de l'entreprise
    # pour éviter le problème "N+1" dans le tableau
    patients = Patient.objects.select_related('entreprise').order_by('-date_creation')
    
    if query:
        patients = patients.filter(
            Q(noms__icontains=query) | 
            Q(code_patient__icontains=query) |
            Q(entreprise__nom__icontains=query) # Permet de chercher par entreprise !
        )
    
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if (role and role.fonctionKey) else None

    return render(request, 'back-end/patient/liste_patients.html', {
        'patients': patients,
        'fonctionKey': fonctionKey
    })

# 19
# ==================================================================================================
#  MODIFICATION DES PATIENT(E)S 
# ==================================================================================================
@login_required
def modifier_patient(request, pk):
    patient = get_object_or_404(Patient, pk=pk)
    
    if request.method == 'POST':
        form = PatientForm(request.POST, instance=patient)
        if form.is_valid():
            form.save()
            messages.success(request, f"La fiche de {patient.noms} a été mise à jour.")
            return redirect('enregistrement_patient')
    else:
        form = PatientForm(instance=patient)
    
    # verification de la fonction
    role = Fonction.objects.filter(userKey = request.user).first()
    fonctionKey = role.fonctionKey.roleName if role else None

    return render(request, 'back-end/patient/modifier_patient.html', {
        'form': form,
        'patient': patient ,
        'fonctionKey' : fonctionKey
    })

# 20
# ==================================================================================================
# PAIEMENT DE LA FICHE
# ==================================================================================================
@login_required
def payer_fiche(request, patient_id):
    patient = get_object_or_404(Patient, id=patient_id)
    
    # 0. Récupérer le taux de change
    config = ConfigurationHopital.objects.first()
    taux = config.taux_usd_en_cdf if config else Decimal('2800.00')


    # 1. Récupérer la prestation "Fiche"
    try:
        prestation_fiche = Prestation.objects.get(categorie='ADM', libelle__icontains="Fiche")
    except (Prestation.DoesNotExist, Prestation.MultipleObjectsReturned):
        prestation_fiche = Prestation.objects.filter(categorie='ADM', libelle__icontains="Fiche").first()
        
    if not prestation_fiche:
        messages.error(request, "La prestation 'Fiche' n'est pas configurée.")
        return redirect('enregistrement_patient')
    
    prix_fiche_usd = Decimal(str(prestation_fiche.prix))


    # 2. Calcul du cumul déjà payé
    paiements_existants = Paiement.objects.filter(patient=patient, service='FICHE')
    total_deja_paye_usd = Decimal('0.00')
    
    for p in paiements_existants:
        if p.devise == 'CDF':
            total_deja_paye_usd += p.montant_verse / taux
        else:
            total_deja_paye_usd += p.montant_verse


    reste_a_payer_usd = prix_fiche_usd - total_deja_paye_usd


    if request.method == 'POST':
        montant_saisi = Decimal(request.POST.get('montant', 0))
        devise = request.POST.get('devise')


        montant_test_usd = montant_saisi
        if devise == 'CDF':
            montant_test_usd = montant_saisi / taux


        if montant_test_usd > (reste_a_payer_usd + Decimal('0.01')):
            messages.error(request, f"Le montant dépasse le reste à payer ({reste_a_payer_usd:.2f} USD).")
        elif montant_saisi > 0:
            # Enregistrement du paiement
            Paiement.objects.create(
                patient=patient,
                service='FICHE',
                montant_verse=montant_saisi,
                devise=devise,
                caissier=request.user
            )
            
            # --- NOUVELLE LOGIQUE DE VÉRIFICATION ---
            # On recalcule le total après le nouveau paiement
            nouveau_total_usd = total_deja_paye_usd + montant_test_usd
            
            # Si le total atteint ou dépasse le prix (avec marge d'erreur 0.01)
            if nouveau_total_usd >= (prix_fiche_usd - Decimal('0.01')):
                patient.fiche_payee = True  # Assure-toi que ce champ existe dans ton modèle Patient
                patient.save()
                messages.success(request, f"Paiement terminé. La fiche de {patient.noms} est maintenant validée.")
            else:
                messages.success(request, f"Paiement de {montant_saisi} {devise} enregistré. Reste : {(prix_fiche_usd - nouveau_total_usd):.2f} USD")
            
            # REDIRECTION VERS LA SAISIE DES SIGNES VITAUX AVEC LE MÊME PATIENT
            return redirect('saisir_signes', patient_id=patient.id)


    # ... reste du contexte ...
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role else None


    context = {
        'patient': patient,
        'reste_a_payer': reste_a_payer_usd,
        'reste_a_payer_cdf': reste_a_payer_usd * taux,
        'taux': taux,
        'prix_fiche': prix_fiche_usd,
        'libelle_prestation': prestation_fiche.libelle,
        'fonctionKey': fonctionKey,
        'deja_paye': patient.fiche_payee  # Pour l'utiliser dans le template si besoin
    }
    return render(request, 'back-end/finance/payer_fiche.html', context)
# 21
# ==================================================================================================
# HISTORIQUE DE PAIEMENT
# ==================================================================================================
@login_required
def historique_paiements(request, patient_id):
    from decimal import Decimal
    from django.db.models import Sum, Q
    from django.shortcuts import get_object_or_404, render

    from .models import Patient, ConfigurationHopital, DemandeExamen, BlocOperatoire, Paiement, Fonction

    patient = get_object_or_404(Patient, id=patient_id)

    # 1. Taux de conversion (centralisé)
    taux = ConfigurationHopital.get_taux()  # 1 USD = X CDF

    # 2. COÛT DE LA FICHE
    cout_fiche = Decimal(str(getattr(patient.service, 'prix', 0))) if patient.service else Decimal('0.00')

    # 3. EXAMENS COMMANDÉS
    demandes_examens = DemandeExamen.objects.filter(
        consultation__triage__patient=patient
    ).select_related('prestation').order_by('date_demande')

    examens_data = []
    total_cout_examens = Decimal('0.00')

    for demande in demandes_examens:
        cout_examen = demande.prestation.prix if demande.prestation and demande.prestation.prix else Decimal('0.00')
        examens_data.append({
            'demande': demande,
            'examen': demande.prestation.libelle if demande.prestation else 'Examen inconnu',
            'cout': cout_examen,
            'paye': Decimal('0.00'),
            'reste': cout_examen,
        })
        total_cout_examens += cout_examen

    # 4. BLOC OPÉRATOIRE
    bloc = BlocOperatoire.objects.filter(consultation__triage__patient=patient).first()
    cout_bloc = bloc.prestation.prix if (bloc and bloc.prestation) else Decimal('0.00')

    # 5. TOTAL À PAYER
    total_a_payer = cout_fiche + total_cout_examens + cout_bloc

    # 6. TOUS LES PAIEMENTS DU PATIENT
    paiements = Paiement.objects.filter(patient=patient).order_by('date_paiement')
    recettes = paiements.aggregate(
        usd=Sum('montant_verse', filter=Q(devise='USD')),
        cdf=Sum('montant_verse', filter=Q(devise='CDF'))
    )

    total_paye_usd = recettes['usd'] or Decimal('0.00')
    total_paye_cdf = recettes['cdf'] or Decimal('0.00')

    # Conversion CDF → USD pour le total payé
    total_paye = total_paye_usd + (total_paye_cdf / taux)

    # 7. ALLOCATION DES PAIEMENTS (FICHE → EXAMENS → BLOC)
    reste_a_allouer = total_paye

    # 7.1 Payer la fiche d'abord
    if reste_a_allouer >= cout_fiche:
        fiche_payee = True
        reste_a_allouer -= cout_fiche
    else:
        fiche_payee = False
        reste_a_allouer = Decimal('0.00')

    # 7.2 Payer les examens dans l'ordre
    for examen in examens_data:
        if reste_a_allouer <= 0:
            break

        if reste_a_allouer >= examen['cout']:
            examen['paye'] = examen['cout']
            examen['reste'] = Decimal('0.00')
            reste_a_allouer -= examen['cout']
        else:
            examen['paye'] = reste_a_allouer
            examen['reste'] = examen['cout'] - reste_a_allouer
            reste_a_allouer = Decimal('0.00')

    # 7.3 Payer le bloc
    bloc_paye = Decimal('0.00')
    reste_bloc = cout_bloc

    if reste_a_allouer > 0:
        if reste_a_allouer >= cout_bloc:
            bloc_paye = cout_bloc
            reste_bloc = Decimal('0.00')
        else:
            bloc_paye = reste_a_allouer
            reste_bloc = cout_bloc - reste_a_allouer

    # 8. RESTE TOTAL À PAYER
    reste_total = max(Decimal('0.00'), total_a_payer - total_paye)

    # 9. CALCULS EN CDF
    total_a_payer_cdf = total_a_payer * taux
    total_paye_cdf_calc = total_paye * taux
    reste_total_cdf = reste_total * taux

    context = {
        'patient': patient,
        'paiements_liste': paiements.order_by('-date_paiement'),
        'cout_fiche': cout_fiche,
        'fiche_payee': fiche_payee,
        'examens': examens_data,
        'total_cout_examens': total_cout_examens,
        'bloc': {
            'existe': bloc is not None,
            'cout': cout_bloc,
            'paye': bloc_paye,
            'reste': reste_bloc,
        } if bloc else None,
        'total_a_payer': total_a_payer,
        'total_a_payer_cdf': total_a_payer_cdf,
        'total_paye': total_paye,
        'total_paye_usd': total_paye_usd,
        'total_paye_cdf': total_paye_cdf,
        'reste_a_payer': reste_total,
        'reste_a_payer_cdf': reste_total_cdf,
        'taux': taux,
        'fonctionKey': (
            Fonction.objects.filter(userKey=request.user).first().fonctionKey.roleName
            if Fonction.objects.filter(userKey=request.user).first()
            else None
        ),
    }

    return render(request, 'back-end/finance/historique.html', context)

# 22
# ==================================================================================================
# IMPRIMER FACTURE
# ==================================================================================================
@login_required
def imprimer_recu_direct(request, paiement_id):
    paiement = get_object_or_404(Paiement, id=paiement_id)

    date_reelle = paiement.date_paiement
    taux = Decimal(str(getattr(ConfigurationHopital.objects.first(), 'taux_change', 1660)))

    # 🛠️ RÉCUPÉRER CE QUI A ÉTÉ PAYÉ
    items_payes = []
    total_detaille = Decimal('0.00')

    # 1. FICHE
    if paiement.service == 'FICHE':
        if paiement.patient and paiement.patient.service:
            items_payes.append({
                'designation': f"Fiche de consultation - {paiement.patient.service.nom}",
                'prix': paiement.montant_verse,  # ← corrigé ici
            })
            total_detaille += paiement.montant_verse  # ← corrigé ici

    # 2. CONSULTATION
    elif paiement.service == 'CONSULTATION':
        if paiement.consultation:
            items_payes.append({
                'designation': f"Consultation - {paiement.consultation.medecin.noms if paiement.consultation.medecin else 'Médecin général'}",
                'prix': paiement.montant_verse,
            })
            total_detaille += paiement.montant_verse

    # 3. LABO / EXAMENS
    elif paiement.service in ['LABO', 'ECHOGRAPHIE', 'RADIO', 'EXAMENS']:
        if paiement.consultation:
            # Récupérer les examens payés
            examens = DemandeExamen.objects.filter(
                consultation=paiement.consultation,
                prestation__categorie=paiement.service
            ).select_related('prestation')

            for examen in examens:
                items_payes.append({
                    'designation': f"Examen - {examen.prestation.libelle}",
                    'prix': examen.prestation.prix,
                })
                total_detaille += examen.prestation.prix

    # 4. SOINS
    elif paiement.service == 'SOIN':
        if paiement.session:
            items_payes.append({
                'designation': f"Session de soins - {paiement.session.id}",
                'prix': paiement.montant_verse,
            })
            total_detaille += paiement.montant_verse
        else:
            items_payes.append({
                'designation': "Soins infirmiers",
                'prix': paiement.montant_verse,
            })
            total_detaille += paiement.montant_verse

    # 5. MATERNITÉ
    elif paiement.service == 'MATERNITE':
        if paiement.dossier_maternite:
            items_payes.append({
                'designation': f"Maternité - {paiement.dossier_maternite.patient.noms}",
                'prix': paiement.montant_verse,
            })
            total_detaille += paiement.montant_verse
        else:
            items_payes.append({
                'designation': "Consultation maternité",
                'prix': paiement.montant_verse,
            })
            total_detaille += paiement.montant_verse

    # 6. CHIRURGIE / BLOC
    elif paiement.service == 'CHIRURGIE':
        if paiement.bloc_op:
            items_payes.append({
                'designation': f"Chirurgie - {paiement.bloc_op.prestation.libelle if paiement.bloc_op.prestation else 'Acte chirurgical'}",
                'prix': paiement.montant_verse,
            })
            total_detaille += paiement.montant_verse

    # 7. DIALYSE
    elif paiement.service == 'DIALYSE':
        if paiement.prescription_dialyse:
            items_payes.append({
                'designation': f"Dialyse - Prescription #{paiement.prescription_dialyse.id}",
                'prix': paiement.montant_verse,
            })
            total_detaille += paiement.montant_verse

    # 8. SÉANCE DIALYSE
    elif paiement.service == 'SEANCE_DIALYSE':
        if paiement.seance_dialyse:
            items_payes.append({
                'designation': f"Séance de dialyse - {paiement.seance_dialyse.date_seance}",
                'prix': paiement.montant_verse,
            })
            total_detaille += paiement.montant_verse

    # 9. CONSOMMABLE DIALYSE
    elif paiement.service == 'CONSOMMABLE_DIALYSE':
        if paiement.consommation_dialyse:
            items_payes.append({
                'designation': f"Consommable dialyse - Séance {paiement.consommation_dialyse.seance.id if paiement.consommation_dialyse.seance else ''}",
                'prix': paiement.montant_verse,
            })
            total_detaille += paiement.montant_verse

    # 10. HOSPITALISATION
    elif paiement.service == 'HOSPITALISATION':
        if paiement.hospitalisation:
            items_payes.append({
                'designation': f"Hospitalisation - {paiement.hospitalisation.patient.noms}",
                'prix': paiement.montant_verse,
            })
            total_detaille += paiement.montant_verse

    # 11. CONSULTATION PRÉNATALE
    elif paiement.service == 'CONS_PRENATALE':
        if paiement.consultation_prenatale:
            items_payes.append({
                'designation': f"Consultation prénatale - {paiement.consultation_prenatale.patient.noms if paiement.consultation_prenatale.patient else 'CPN'}",
                'prix': paiement.montant_verse,
            })
            total_detaille += paiement.montant_verse

    # 12. CARTE FIDÉLITÉ
    elif paiement.service == 'CARTE_FIDELITE':
        items_payes.append({
            'designation': "Carte de fidélité",
            'prix': paiement.montant_verse,
        })
        total_detaille += paiement.montant_verse

    # 13. PHARMACIE
    elif paiement.service == 'PHARMACIE':
        items_payes.append({
            'designation': "Médicaments / Pharmacie",
            'prix': paiement.montant_verse,
        })
        total_detaille += paiement.montant_verse

    # 14. EXAMEN EXTERNE
    elif paiement.service == 'EXAMEN_EXTERNE':
        if paiement.demande_examen_externe:
            items_payes.append({
                'designation': f"Examen externe - {paiement.demande_examen_externe}",
                'prix': paiement.montant_verse,
            })
            total_detaille += paiement.montant_verse

    # 15. ENTREPRISE
    elif paiement.service == 'ENTREPRISE':
        if paiement.entreprise:
            items_payes.append({
                'designation': f"Paiement entreprise - {paiement.entreprise.nom}",
                'prix': paiement.montant_verse,
            })
            total_detaille += paiement.montant_verse

    # 16. DÉCÈS
    elif paiement.service == 'DECES':
        items_payes.append({
            'designation': "Acte de décès",
            'prix': paiement.montant_verse,
        })
        total_detaille += paiement.montant_verse

    # DEFAULT
    else:
        items_payes.append({
            'designation': f"{paiement.get_service_display()}",
            'prix': paiement.montant_verse,
        })
        total_detaille += paiement.montant_verse

    context = {
        'paiement': paiement,
        'patient': paiement.patient,
        'date_paiement_fix': date_reelle,
        'items_payes': items_payes,
        'total_detaille': total_detaille,
        'taux': taux,
        'montant_cdf': paiement.montant_verse * taux if paiement.devise == 'USD' else paiement.montant_verse,
    }

    return render(request, 'back-end/finance/ticket_paiement.html', context)
# 23
# ==================================================================================================
# PATIENT LISTE D'ATTENTE TRIAGE
# ==================================================================================================
@login_required
def liste_attente_triage(request):

  # ----------------------------------------------------------
  # TAUX ET PRIX DE LA FICHE
  # ----------------------------------------------------------

  taux = ConfigurationHopital.get_taux()

  prestation_fiche = (
    Prestation.objects
    .filter(
      categorie='ADM',
      libelle__icontains='Fiche'
    )
    .first()
  )

  prix_fiche_usd = (
    prestation_fiche.prix
    if prestation_fiche
    else Decimal('6.00')
  )

  # ----------------------------------------------------------
  # PATIENTS
  # ----------------------------------------------------------

  # CHANGEMENT 1 : on a ajouté 'couple__campagne'

  patients_liste = (
    Patient.objects
    .select_related(
      'campagne',
      'couple',
      'couple__campagne',
    )
    .all()
    .order_by(
      '-date_creation'
    )
  )

  for patient in patients_liste:

    # --------------------------------------------------------
    # TROUVER LA CAMPAGNE DU PATIENT
    # --------------------------------------------------------

    # CHANGEMENT 2 : on regarde aussi dans le couple

    campagne = None

    if patient.campagne_id:
      # patient inscrit seul à la campagne
      campagne = patient.campagne

    elif patient.couple_id:
      # patient inscrit en couple
      campagne = patient.couple.campagne

    # --------------------------------------------------------
    # VÉRIFICATION CAMPAGNE
    # --------------------------------------------------------

    patient.est_inscrit_campagne = (
      campagne is not None
    )

    if campagne:
      patient.nom_campagne = campagne.nom
      patient.campagne_active = campagne.active
    else:
      patient.nom_campagne = ''
      patient.campagne_active = False

    # --------------------------------------------------------
    # RÈGLE FICHE
    # --------------------------------------------------------

    # Un patient de campagne ne doit pas être bloqué
    # par le paiement de la fiche.

    if patient.est_inscrit_campagne:

      patient.a_solde_fiche = True
      patient.total_fiche_usd = Decimal('0.00')
      patient.doit_payer_fiche = False

    elif patient.type_patient != 'SIMPLE':

      patient.a_solde_fiche = True
      patient.total_fiche_usd = Decimal('0.00')
      patient.doit_payer_fiche = False

    else:

      patient.doit_payer_fiche = True

      paiements_fiche = (
        Paiement.objects
        .filter(
          patient=patient,
          service='FICHE'
        )
      )

      total_paye_usd = Decimal('0.00')

      for paiement in paiements_fiche:

        if paiement.devise == 'USD':
          montant_usd = paiement.montant_verse
        else:
          montant_usd = paiement.montant_verse / taux

        total_paye_usd += montant_usd

      patient.total_fiche_usd = total_paye_usd

      patient.a_solde_fiche = (
        total_paye_usd >= prix_fiche_usd
      )

    # --------------------------------------------------------
    # SIGNES VITAUX
    # --------------------------------------------------------

    patient.a_signes_vitaux_deja_pris = (
      SigneVital.objects
      .filter(
        patient=patient
      )
      .exists()
    )

    # --------------------------------------------------------
    # AUTORISATION DE PRÉLÈVEMENT
    # --------------------------------------------------------

    if patient.est_inscrit_campagne:
      patient.peut_faire_prelevement = True
    else:
      patient.peut_faire_prelevement = (
        patient.a_solde_fiche
      )

  # ----------------------------------------------------------
  # RÔLE
  # ----------------------------------------------------------

  role = (
    Fonction.objects
    .filter(
      userKey=request.user
    )
    .first()
  )

  fonctionKey = (
    role.fonctionKey.roleName
    if role and role.fonctionKey
    else None
  )

  # ----------------------------------------------------------
  # AFFICHAGE
  # ----------------------------------------------------------

  return render(
    request,
    'back-end/infirmerie/liste_attente.html',
    {
      'patients': patients_liste,
      'taux': taux,
      'prix_fiche': prix_fiche_usd,
      'fonctionKey': fonctionKey,
    }
  )



# 24
# ==================================================================================================
# PATIENT SIGNE VITAUX
# ==================================================================================================
@login_required
def saisir_signes(request, patient_id):
    patient = get_object_or_404(Patient, id=patient_id)
    today = timezone.now().date()
    
    # On vérifie si un prélèvement non consulté existe déjà pour aujourd'hui
    triage_existant = SigneVital.objects.filter(
        patient=patient,
        date_prelevement__date=today,  
        est_consulte=False
    ).first()

    if request.method == 'POST':
        try:
            if triage_existant:
                # [MODE MISE À JOUR] : Le patient existe déjà, on écrase les anciennes valeurs
                triage_existant.temperature = request.POST.get('temp')
                triage_existant.poids = request.POST.get('poids')
                triage_existant.tension_arterielle = request.POST.get('tension')
                triage_existant.frequence_cardiaque = request.POST.get('pouls')
                triage_existant.frequence_respiratoire = request.POST.get('f_resp')
                triage_existant.saturation_oxygene = request.POST.get('spo2')
                triage_existant.infirmier = request.user  # L'infirmier qui fait la modification
                triage_existant.date_prelevement = timezone.now()  # On actualise l'heure du prélèvement
                triage_existant.save()
                
                messages.success(request, f"Les signes vitaux de {patient.noms} ont été actualisés avec succès.")
            else:
                # [MODE CRÉATION] : Premier prélèvement de la journée pour ce patient
                SigneVital.objects.create(
                    patient=patient,
                    temperature=request.POST.get('temp'),
                    poids=request.POST.get('poids'),
                    tension_arterielle=request.POST.get('tension'),
                    frequence_cardiaque=request.POST.get('pouls'),
                    frequence_respiratoire=request.POST.get('f_resp'),
                    saturation_oxygene=request.POST.get('spo2'),
                    infirmier=request.user,
                    est_consulte=False 
                )
                messages.success(request, f"Signes vitaux de {patient.noms} enregistrés avec succès.")
                
            return redirect('liste_attente_triage')
            
        except Exception as e:
            messages.error(request, f"Une erreur s'est produite lors de l'enregistrement : {str(e)}")

    else:
        # En mode GET : Si le patient a déjà des constantes saisies aujourd'hui
        if triage_existant:
            messages.info(
                request, 
                f"Note : Ce patient a déjà été prélevé aujourd'hui à {triage_existant.date_prelevement.strftime('%H:%M')}. "
                "Modifier les valeurs ci-dessous mettra à jour sa fiche en attente."
            )

    # Gestion des rôles pour l'interface
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role else None

    return render(request, 'back-end/infirmerie/form_triage.html', {
        'patient': patient, 
        'fonctionKey': fonctionKey,
        'triage_existant': triage_existant  # Passe ceci au HTML pour injecter les `value="{{ triage_existant.temperature }}"` dans les inputs
    })
# 25
# ==================================================================================================
# PATIENT LISTE GLOBALE SIGNE VITAUX 
# ==================================================================================================
@login_required
def liste_globale_triage(request):
    # On récupère tous les signes vitaux, mais on ne garde qu'un seul exemplaire par patient
    # On trie par date pour avoir les derniers prélèvements en haut
    historique_global = SigneVital.objects.select_related('patient', 'infirmier').all().order_by('-date_prelevement')

    # Gestion du rôle pour le sidebar
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role else None

    context = {
        'fonctionKey': fonctionKey,
        'historique': historique_global,
    }
    return render(request, 'back-end/infirmerie/liste_globale_triage.html', context)

# 26
# ==================================================================================================
# PATIENT SIGNE VITAUX  HISTORIQUE
# ==================================================================================================
@login_required
def historique_signes_vitaux(request, patient_id):
    # On récupère le patient spécifique ou erreur 404
    patient = get_object_or_404(Patient, id=patient_id)
    
    # On récupère tout l'historique des prélèvements pour ce patient
    # trié du plus récent au plus ancien
    historique = SigneVital.objects.filter(patient=patient).order_by('-date_prelevement')
    
    # Récupération du rôle pour le sidebar (ton système habituel)
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role else None

    context = {
        'patient': patient,
        'historique': historique,
        'fonctionKey': fonctionKey,
    }
    return render(request, 'back-end/infirmerie/historique_signes.html', context)


# 27
# ==================================================================================================
# MEDECIN LISTE CONSULTATION VOIR SIGNE VITAUX
# ==================================================================================================
@login_required
def liste_consultation_medecin(request):
    """
    Vue pour la liste de consultation du médecin.

    Affiche :
    - Les patients ayant déjà des signes vitaux.
    - Les patients inscrits à une campagne.
    - Les patients en couple.

    - Non consultés : bouton "Consulter".
    - Consultés : bouton "Modifier".

    Les nouvelles informations apparaissent en premier.
    """

    # ==========================================================
    # 1. FILTRE
    # ==========================================================
    filtre = request.GET.get('filtre', 'tous')

    # ==========================================================
    # 2. PATIENTS AYANT DEJA DES SIGNES VITAUX
    # ==========================================================
    patients_prets = (
        SigneVital.objects
        .select_related(
            'patient',
            'infirmier',
            'session',
            'patient__campagne',
            'patient__couple',
        )
        .prefetch_related(
            'session__items__prestation'
        )
        .order_by(
            'est_consulte',
            '-date_prelevement'
        )
    )

    # ==========================================================
    # 3. FILTRES
    # ==========================================================
    if filtre == 'avec_session':
        patients_prets = patients_prets.filter(
            session__isnull=False
        )

    elif filtre == 'sans_session':
        patients_prets = patients_prets.filter(
            session__isnull=True
        )

    elif filtre == 'campagne':
        patients_prets = patients_prets.filter(
            patient__campagne__isnull=False
        )

    elif filtre == 'couples':
        patients_prets = patients_prets.filter(
            patient__couple__isnull=False
        )

    # ==========================================================
    # 4. PATIENTS DE CAMPAGNE SANS SIGNES VITAUX
    # ==========================================================
    patients_campagne = (
        Patient.objects
        .filter(
            campagne__isnull=False
        )
        .select_related(
            'campagne',
            'couple',
        )
        .exclude(
            signes_vitaux__isnull=False
        )
        .order_by(
            '-date_creation',
            'couple__id',
            'position_couple'
        )
    )

    if filtre == 'avec_session' or filtre == 'sans_session':
        patients_campagne = Patient.objects.none()

    elif filtre == 'couples':
        patients_campagne = patients_campagne.filter(
            couple__isnull=False
        )

    # ==========================================================
    # 5. ROLE UTILISATEUR
    # ==========================================================
    role = Fonction.objects.filter(
        userKey=request.user
    ).first()

    fonctionKey = (
        role.fonctionKey.roleName
        if role and role.fonctionKey
        else None
    )

    # ==========================================================
    # 6. LISTE FINALE
    # ==========================================================
    liste_finale = []

    # Patients avec signes vitaux
    for signe in patients_prets:
        patient = signe.patient

        liste_finale.append({
            'type': 'signe_vital',
            'signe': signe,
            'patient': patient,
            'campagne': patient.campagne,
            'couple': patient.couple,
            'est_consulte': signe.est_consulte,
        })

    # Patients de campagne sans signes vitaux
    for patient in patients_campagne:
        liste_finale.append({
            'type': 'campagne',
            'signe': None,
            'patient': patient,
            'campagne': patient.campagne,
            'couple': patient.couple,
            'est_consulte': False,
        })

    # ==========================================================
    # 7. TRI : NOUVELLES INFORMATIONS EN PREMIER
    # ==========================================================
    liste_finale.sort(
        key=lambda item: (
            item['est_consulte'],
            (
                item['signe'].date_prelevement
                if item['signe']
                else item['patient'].date_creation
            ),
        ),
        reverse=False
    )

    # ==========================================================
    # 8. STATISTIQUES
    # ==========================================================
    total_patients = len(liste_finale)

    avec_session_count = sum(
        1 for item in liste_finale
        if item['signe'] and item['signe'].session
    )

    sans_session_count = sum(
        1 for item in liste_finale
        if item['signe'] and not item['signe'].session
    )

    campagne_count = sum(
        1 for item in liste_finale
        if item['campagne']
    )

    # ==========================================================
    # 9. CONTEXT
    # ==========================================================
    context = {
        'fonctionKey': fonctionKey,
        'patients_prets': patients_prets,
        'liste_finale': liste_finale,
        'total_patients': total_patients,
        'avec_session_count': avec_session_count,
        'sans_session_count': sans_session_count,
        'campagne_count': campagne_count,
        'filtre': filtre,
    }

    return render(
        request,
        'back-end/medecin/liste_consultation.html',
        context
    )

# 28
# ==================================================================================================
# MEDECIN MARQUER CONSULTER POUR N'EST PLUS VOIR DANS LA LISTE
# ==================================================================================================
@login_required
def marquer_consulte(request, sv_id):
    """
    Marque un signe vital comme consulté (première consultation)
    et redirige vers la consultation médicale.
    """
    # 1. On récupère le prélèvement spécifique
    signe = get_object_or_404(SigneVital, id=sv_id)
    
    # 2. On marque comme consulté (ne disparaît pas, change juste de statut)
    signe.est_consulte = True
    signe.save()
    
    # 3. Redirection vers l'espace de travail du médecin
    return redirect('consultation_medicale', triage_id=signe.id)

#
# ==================================================================================================
# MODIFICATION DE LA CONSULTATION
# ==================================================================================================
@login_required
def modifier_consultation(request, sv_id):
    """
    Permet de modifier une consultation déjà effectuée.
    """
    # 1. On récupère le prélèvement
    signe = get_object_or_404(SigneVital, id=sv_id)
    
    # 2. Redirection vers la consultation médicale (mode modification)
    return redirect('consultation_medicale', triage_id=signe.id)

# =======================================================================================================
# modification de la consultation par le medecin
# =======================================================================================================
@login_required
def modifier_consultation_medecin(
    request,
    consultation_id
):
    """
    Modifier une consultation existante :
    - données cliniques ;
    - examens ;
    - ordonnance d'urgence.
    """

    consultation = get_object_or_404(
        Consultation.objects.select_related(
            'triage__patient',
            'medecin'
        ),
        pk=consultation_id
    )

    # Vérification des permissions
    role_obj = (
        Fonction.objects
        .filter(
            userKey=request.user
        )
        .first()
    )

    fonction_key = (
        role_obj.fonctionKey.roleName
        if role_obj and role_obj.fonctionKey
        else None
    )

    roles_autorises = [
        'admin',
        'medecin',
        'chef',
    ]

    if fonction_key not in roles_autorises:

        messages.error(
            request,
            "Vous n'avez pas la permission "
            "de modifier cette consultation."
        )

        return redirect(
            'liste_consultations'
        )

    # Examens existants
    examens_existants = (
        DemandeExamen.objects
        .filter(
            consultation=consultation
        )
        .select_related(
            'prestation'
        )
    )

    # Ordonnance d'urgence existante
    prescription_urgence = (
        Ordonnance.objects
        .filter(
            consultation=consultation,
            type_ordonnance='URGENCE'
        )
        .first()
    )

    lignes_medocs = (
        LigneMedicament.objects
        .filter(
            ordonnance=prescription_urgence
        )
        if prescription_urgence
        else []
    )

    if request.method == 'POST':

        try:

            with transaction.atomic():

                # ==================================================
                # A. MISE À JOUR DES DONNÉES CLINIQUES
                # ==================================================

                consultation.motif_consultation = (
                    request.POST.get(
                        'motif_consultation',
                        ''
                    )
                )

                consultation.antecedent = (
                    request.POST.get(
                        'antecedent',
                        ''
                    )
                )

                consultation.histoire_maladie = (
                    request.POST.get(
                        'histoire_maladie',
                        ''
                    )
                )

                consultation.complement_d_anamnese = (
                    request.POST.get(
                        'complement_d_anamnese',
                        ''
                    )
                )

                consultation.examen_physique = (
                    request.POST.get(
                        'examen_physique',
                        ''
                    )
                )

                consultation.hypothese_diagnostique = (
                    request.POST.get(
                        'hypothese_diagnostique',
                        ''
                    )
                )

                consultation.save()

                # ==================================================
                # B. GESTION DES EXAMENS
                # ==================================================

                examens_ids = request.POST.getlist(
                    'examens_ids'
                )

                examens_ids = [
                    str(examen_id)
                    for examen_id in examens_ids
                ]

                # Supprimer les anciens examens
                # qui ne sont plus sélectionnés
                for examen in examens_existants:

                    if str(
                        examen.prestation_id
                    ) not in examens_ids:

                        examen.delete()

                # Ajouter ou modifier les examens
                for examen_id in examens_ids:

                    prestation = get_object_or_404(
                        Prestation,
                        id=examen_id,
                        actif=True
                    )

                    examen_existant = (
                        DemandeExamen.objects
                        .filter(
                            consultation=consultation,
                            prestation=prestation
                        )
                        .first()
                    )

                    qty_value = request.POST.get(
                        f'qty_{examen_id}',
                        1
                    )

                    try:

                        qty_value = int(
                            qty_value
                        )

                    except (
                        TypeError,
                        ValueError
                    ):

                        qty_value = 1

                    if qty_value < 1:

                        qty_value = 1

                    if examen_existant:

                        if (
                            examen_existant.quantite
                            != qty_value
                        ):

                            examen_existant.quantite = (
                                qty_value
                            )

                            examen_existant.save(
                                update_fields=[
                                    'quantite'
                                ]
                            )

                    else:

                        DemandeExamen.objects.create(
                            consultation=consultation,
                            prestation=prestation,
                            quantite=qty_value,
                            statut='EN_ATTENTE'
                        )

                # ==================================================
                # C. GESTION DE L'ORDONNANCE D'URGENCE
                # ==================================================

                noms_medocs = request.POST.getlist(
                    'nom_medicament'
                )

                posologies = request.POST.getlist(
                    'posologie'
                )

                durees = request.POST.getlist(
                    'duree'
                )

                ordonnance, created = (
                    Ordonnance.objects.get_or_create(
                        consultation=consultation,
                        type_ordonnance='URGENCE'
                    )
                )

                LigneMedicament.objects.filter(
                    ordonnance=ordonnance
                ).delete()

                for index, nom in enumerate(
                    noms_medocs
                ):

                    if nom and nom.strip():

                        posologie = (
                            posologies[index]
                            if index < len(posologies)
                            else ''
                        )

                        duree = (
                            durees[index]
                            if index < len(durees)
                            else ''
                        )

                        LigneMedicament.objects.create(
                            ordonnance=ordonnance,
                            nom_medicament=nom.strip(),
                            posologie=posologie,
                            duree=duree,
                            statut='EN_COURS'
                        )

                messages.success(
                    request,
                    f"Consultation de "
                    f"{consultation.triage.patient.noms} "
                    f"modifiée avec succès !"
                )

                return redirect(
                    'liste_consultations'
                )

        except Exception as erreur:

            messages.error(
                request,
                f"Erreur lors de la modification : "
                f"{str(erreur)}"
            )

    # ==========================================================
    # EXAMENS DISPONIBLES
    # ==========================================================

    examens_disponibles = (
        Prestation.objects
        .filter(
            categorie__in=[
                'LABO',
                'ECHO',
                'RADIO',
                'GYNECO',
                'DIALYSE',
                'MED' , 
                'CHIR'
            ],
            actif=True
        )
        .order_by(
            'categorie',
            'libelle'
        )
    )

    context = {
        'consultation': consultation,
        'examens_existants': examens_existants,
        'lignes_medocs': lignes_medocs,
        'examens_disponibles': examens_disponibles,
        'fonctionKey': fonction_key,
    }

    return render(
        request,
        'back-end/medecin/'
        'modifier_consultation_medecin.html',
        context
    )
# 30
# ==================================================================================================
# MEDECIN   CONSULTATION PATIENT
# ==================================================================================================

# ==========================================================
# VUE 1 : consultation_medicale
# ----------------------------------------------------------
# CHANGEMENT : après l'enregistrement des examens choisis
# par le médecin, on crée aussi automatiquement les examens
# de la campagne du patient (sans doublon).
# Le reste de la vue est identique à ton code.
# ==========================================================
 
@login_required
def consultation_medicale(request, triage_id):

  # Récupération du triage avec la campagne du patient
  triage = get_object_or_404(
    SigneVital.objects.select_related(
      'patient',
      'patient__campagne'
    ),
    id=triage_id
  )

  # Consultation existante pour ce triage
  consultation = Consultation.objects.filter(
    triage=triage
  ).first()

  # Protection contre les doublons
  if triage.est_consulte and consultation is not None:

    messages.warning(
      request,
      f"Le dossier de consultation de "
      f"{triage.patient.noms} est déjà clôturé."
    )

    return redirect('liste_consultation_medecin')

  if request.method == 'POST':

    # Deuxième protection contre les doublons
    if Consultation.objects.filter(
      triage=triage
    ).exists():

      messages.error(
        request,
        "Cette consultation a déjà été enregistrée."
      )

      return redirect('liste_consultation_medecin')

    form = ConsultationForm(
      request.POST,
      instance=consultation
    )

    examens_ids = request.POST.getlist('examens_ids')
    noms_medocs = request.POST.getlist('nom_medicament')
    posologies = request.POST.getlist('posologie')
    durees = request.POST.getlist('duree')

    admettre_maternite_requested = (
      request.POST.get('admettre_maternite') == '1'
    )

    if form.is_valid():

      try:

        with transaction.atomic():

          # Vérification finale anti-doublon
          if Consultation.objects.filter(
            triage=triage
          ).exists():

            raise Exception(
              "Ce patient a déjà été pris en charge."
            )

          # Enregistrement de la consultation
          consultation_obj = form.save(commit=False)
          consultation_obj.triage = triage
          consultation_obj.medecin = request.user
          consultation_obj.save()

          # Suppression des anciens examens en attente
          DemandeExamen.objects.filter(
            consultation=consultation_obj,
            statut='EN_ATTENTE'
          ).delete()

          # Enregistrement des examens choisis
          for examen_id in examens_ids:

            prestation = get_object_or_404(
              Prestation,
              id=examen_id
            )

            quantite = request.POST.get(
              f'qty_{examen_id}',
              1
            )

            DemandeExamen.objects.create(
              consultation=consultation_obj,
              prestation=prestation,
              quantite=quantite,
              statut='EN_ATTENTE'
            )

          # ------------------------------------------------
          # Examens OBLIGATOIRES de la campagne du patient
          # (créés automatiquement, sans paiement)
          # ------------------------------------------------
          campagne_du_patient = triage.patient.campagne

          if campagne_du_patient:

            lignes_campagne = CampagnePrestation.objects.filter(
              campagne=campagne_du_patient,
              actif=True,
              obligatoire=True
            )

            for ligne in lignes_campagne:

              # On ne crée pas l'examen s'il existe déjà
              # (par exemple si le médecin l'a déjà coché)
              deja_cree = DemandeExamen.objects.filter(
                consultation=consultation_obj,
                prestation_id=ligne.prestation_id
              ).exists()

              if not deja_cree:
                DemandeExamen.objects.create(
                  consultation=consultation_obj,
                  prestation_id=ligne.prestation_id,
                  quantite=1,
                  statut='EN_ATTENTE'
                )

          # Ordonnance d'urgence
          medicaments_valides = [
            nom.strip()
            for nom in noms_medocs
            if nom and nom.strip()
          ]

          if medicaments_valides:

            ordonnance, created = Ordonnance.objects.get_or_create(
              consultation=consultation_obj,
              type_ordonnance='URGENCE'
            )

            LigneMedicament.objects.filter(
              ordonnance=ordonnance
            ).delete()

            for index, nom in enumerate(medicaments_valides):

              posologie = (
                posologies[index]
                if index < len(posologies)
                else ''
              )

              duree = (
                durees[index]
                if index < len(durees)
                else ''
              )

              LigneMedicament.objects.create(
                ordonnance=ordonnance,
                nom_medicament=nom,
                posologie=posologie,
                duree=duree,
                statut='EN_COURS'
              )

          # Clôture du triage
          triage.est_consulte = True
          triage.save(
            update_fields=['est_consulte']
          )

        # Admission en maternité
        if admettre_maternite_requested:

          if triage.patient.sexe != 'F':

            messages.error(
              request,
              "Impossible d'admettre ce patient "
              "en maternité : ce n'est pas une femme."
            )

            return redirect('liste_consultation_medecin')

          messages.success(
            request,
            f"La consultation de "
            f"{triage.patient.noms} a été enregistrée."
          )

          return redirect(
            'admettre_maternite',
            patient_id=triage.patient.id
          )

        messages.success(
          request,
          f"La consultation de "
          f"{triage.patient.noms} a été enregistrée "
          f"et clôturée avec succès."
        )

        return redirect('liste_consultation_medecin')

      except Exception as erreur:

        messages.error(
          request,
          f"Une erreur est survenue : {erreur}"
        )

    else:

      messages.error(
        request,
        "Veuillez vérifier les erreurs du formulaire."
      )

  else:

    form = ConsultationForm(
      instance=consultation
    )

  # Catégories d'examens disponibles pour le médecin
  categories_examens = [
    'LABO',
    'ECHO',
    'RADIO',
    'GYNECO',
    'DIALYSE',
    'MED',
    'CHIR'
  ]

  examens_disponibles = Prestation.objects.filter(
    categorie__in=categories_examens
  ).order_by(
    'categorie',
    'libelle'
  )

  # Rôle de l'utilisateur connecté
  role = None

  try:

    role_obj = Fonction.objects.filter(
      userKey=request.user
    ).first()

    if role_obj and role_obj.fonctionKey:
      role = role_obj.fonctionKey.roleName

  except Exception:
    role = None

  # ==========================================================
  # CAMPAGNE DU PATIENT
  # ==========================================================

  # Le patient possède directement une ForeignKey vers Campagne
  campagne_patient = triage.patient.campagne

  # Prestations incluses dans la campagne du patient
  examens_campagne = []

  if campagne_patient:

    examens_campagne = CampagnePrestation.objects.filter(
      campagne=campagne_patient,
      actif=True
    ).select_related(
      'prestation'
    ).order_by(
      'ordre',
      'prestation__libelle'
    )

  # ==========================================================
  # CONTEXTE
  # ==========================================================

  context = {
    'triage': triage,
    'form': form,
    'examens_disponibles': examens_disponibles,
    'consultation': consultation,
    'fonctionKey': role,
    'campagne': campagne_patient,
    'examens_campagne': examens_campagne,
  }

  return render(
    request,
    'back-end/medecin/consultation_medecin.html',
    context
  )



# 30
# ==================================================================================================
# MEDECIN  LISTE DES EXAMENS CONSULTER
# ==================================================================================================
@login_required
def liste_consultations_terminees(request):
    # Optimisation de la requête avec le bon nom de relation : 'examens'
    consultations = Consultation.objects.select_related(
        'triage__patient',      
        'medecin'               
    ).prefetch_related(
        'examens__prestation'  # Utilise 'examens' car related_name='examens'
    ).order_by('-date_creation')

    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role else None
    
    context = {
        'consultations': consultations,
        'fonctionKey': fonctionKey
    }
    return render(request, 'back-end/medecin/liste_consultations.html', context)

# 31
# ==================================================================================================
# MEDECIN  DETAILS CONSULTATION 
# ==================================================================================================
@login_required
def detail_consultation_view(request, pk):
    # On récupère la consultation avec ses relations pour optimiser les requêtes
    consultation = get_object_or_404(
        Consultation.objects.select_related('triage__patient', 'medecin').prefetch_related('examens__prestation'),
        pk=pk
    )

    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role else None

    return render(request, 'back-end/medecin/detail_consultation.html', {'c': consultation, 'fonctionKey':fonctionKey})


# 32
# ==================================================================================================
# MEDECIN  VOIR LES ORDONNANCES D'URGENCE
# ==================================================================================================
@login_required
def liste_ordonnances_urgence(request):
    query = request.GET.get('q')
    
    # 1. Filtre strict sur le type 'URGENCE' et correction du tri avec 'date_prescrite'
    ordonnances_list = Ordonnance.objects.filter(
        type_ordonnance='URGENCE'
    ).select_related(
        'consultation__triage__patient',
        'consultation__medecin'
    ).prefetch_related(
        'medicaments'
    ).order_by('-date_prescrite')

    # 2. Recherche par nom de patient ou code patient
    if query:
        ordonnances_list = ordonnances_list.filter(
            Q(consultation__triage__patient__noms__icontains=query) |
            Q(consultation__triage__patient__code_patient__icontains=query)
        )

    # 3. Pagination à 10 éléments par page
    paginator = Paginator(ordonnances_list, 10)
    page = request.GET.get('page')
    
    try:
        ordonnances = paginator.page(page)
    except PageNotAnInteger:
        ordonnances = paginator.page(1)
    except EmptyPage:
        ordonnances = paginator.page(paginator.num_pages)

    # 4. Rôle de l'utilisateur pour la sidebar
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role else None
    
    context = {
        'ordonnances': ordonnances,
        'fonctionKey': fonctionKey
    }
    return render(request, 'back-end/medecin/liste_ordonnances_urgence.html', context)


# 33
# ==================================================================================================
# MEDECIN  ORDONNANCE D'URGENCE
# ==================================================================================================
@login_required
def prescrire_ordonnance_urgence_rapide(request, consultation_id):
    if request.method == 'POST':
        consultation = get_object_or_404(Consultation, id=consultation_id)
        observation = request.POST.get('observation')
        medicaments_text = request.POST.get('medicaments_text') # Contenu texte libre ou liste
        
        # 1. Création de l'ordonnance d'urgence
        ordonnance = Ordonnance.objects.create(
            consultation=consultation,
            type_ordonnance='URGENCE',
            observation=f"{observation} | Produits prescrits : {medicaments_text}" if medicaments_text else observation
        )
        
        messages.success(request, f"Ordonnance d'urgence #{ordonnance.id} créée avec succès pour {consultation.triage.patient.noms} !")
        
    # Redirige vers la page d'où vient l'utilisateur
    return redirect(request.META.get('HTTP_REFERER', 'liste_consultations_terminees'))

# 34
# ==================================================================================================
# RECEPTIONNISTE PAIEMENT DES EXAM
# ==================================================================================================
@login_required
def encaisser_examens_prescrits(request, consultation_id):
  from decimal import Decimal
  from django.contrib.auth.decorators import login_required
  from django.shortcuts import get_object_or_404, redirect, render
  from django.utils import timezone
  from django.db.models import Sum

  from .models import (
    Consultation,
    ConfigurationHopital,
    Paiement,
    Fonction,
    CampagnePrestation
  )

  # Paiements qui ne concernent PAS les examens
  # (on ne les compte pas pour les patients de campagne)
  SERVICES_NON_EXAMENS = ['CAMPAGNE', 'FICHE', 'CONSULTATION']

  consultation = get_object_or_404(Consultation, id=consultation_id)
  examens = consultation.examens.all()

  # ------------------------------------------------
  # 1. Récupération du taux via la méthode centralisée
  # ------------------------------------------------
  taux = ConfigurationHopital.get_taux()  # 1 USD = X CDF

  # ------------------------------------------------
  # 2. CHANGEMENT : campagne du patient
  #    Les examens de la campagne sont inclus dans le
  #    forfait : ils ne se paient pas ici.
  # ------------------------------------------------
  campagne_patient = consultation.triage.patient.campagne

  prestations_campagne_ids = set()

  if campagne_patient:

    prestations_campagne_ids = set(
      CampagnePrestation.objects.filter(
        campagne=campagne_patient,
        actif=True
      ).values_list('prestation_id', flat=True)
    )

  # ------------------------------------------------
  # 3. CHANGEMENT : total à payer (examens HORS campagne)
  #    + liste des examens pour l'affichage
  # ------------------------------------------------
  total_prescrit = Decimal('0.00')
  examens_affiches = []

  for examen in examens.select_related('prestation'):

    # Cet examen est-il inclus dans la campagne ?
    est_campagne = (
      examen.prestation_id in prestations_campagne_ids
    )

    prix_ligne = (
      (examen.prestation.prix or Decimal('0.00'))
      * (examen.quantite or 1)
    )

    examens_affiches.append({
      'libelle': examen.prestation.libelle,
      'quantite': examen.quantite,
      'prix': prix_ligne,
      'est_campagne': est_campagne,
    })

    # Seuls les examens hors campagne sont à payer
    if (
      examen.statut in ['EN_ATTENTE', 'TERMINE']
      and not est_campagne
    ):
      total_prescrit += prix_ligne

  # ------------------------------------------------
  # 4. Somme des paiements DE CETTE CONSULTATION,
  #    convertis en USD
  # ------------------------------------------------
  tous_paiements = Paiement.objects.filter(consultation=consultation)
  total_verse_usd = Decimal('0.00')
  total_reductions_usd = Decimal('0.00')

  for p in tous_paiements:

    # CHANGEMENT : patient de campagne, on ignore les
    # paiements qui ne sont pas des paiements d'examens
    if campagne_patient and p.service in SERVICES_NON_EXAMENS:
      continue

    if p.devise == 'CDF':
      total_verse_usd += (p.montant_verse or Decimal('0.00')) / taux
    else:
      total_verse_usd += (p.montant_verse or Decimal('0.00'))

    total_reductions_usd += (p.montant_reduction or Decimal('0.00'))

  # Reste à payer en USD (référence)
  reste_a_payer_usd = total_prescrit - (total_verse_usd + total_reductions_usd)

  # Reste à payer en CDF (pour le template)
  reste_a_payer_cdf = reste_a_payer_usd * taux

  # ------------------------------------------------
  # 5. Enregistrement du paiement
  # ------------------------------------------------
  if request.method == 'POST':
    try:
      devise = request.POST.get('devise', 'USD')  # 'USD' ou 'CDF'
      montant_recu = Decimal(request.POST.get('montant_verse', 0))  # Dans la devise choisie
      reduction_usd = Decimal(request.POST.get('montant_reduction', 0))  # Réduction toujours en USD

      if montant_recu < 0 or reduction_usd < 0:
        messages.error(request, "Les montants ne peuvent pas être négatifs.")
        return redirect('encaisser_examens', consultation_id=consultation.id)

      # Conversion du reste à payer dans la devise choisie pour vérification
      reste_a_payer_devise = (
        reste_a_payer_usd * taux if devise == 'CDF' else reste_a_payer_usd
      )

      # Réduction convertie dans la devise choisie (pour comparaison)
      reduction_devise = reduction_usd * taux if devise == 'CDF' else reduction_usd

      total_encaisse_devise = montant_recu + reduction_devise

      # Vérification : on ne peut pas payer plus que le reste dans la devise choisie
      if total_encaisse_devise > reste_a_payer_devise:
        messages.error(
          request,
          f"Erreur : Le montant total ({total_encaisse_devise:.2f} {devise}) "
          f"dépasse le reste à payer ({reste_a_payer_devise:.2f} {devise})."
        )
        return redirect('encaisser_examens', consultation_id=consultation.id)

      # Nouveau reste à payer en USD
      # On convertit le montant reçu en USD uniquement pour le calcul du reste
      montant_recu_usd = montant_recu / taux if devise == 'CDF' else montant_recu
      nouveau_reste_usd = reste_a_payer_usd - (montant_recu_usd + reduction_usd)

      Paiement.objects.create(
        patient=consultation.triage.patient,
        consultation=consultation,
        service='EXAMENS',
        montant_verse=montant_recu,          # gardé tel quel (USD ou CDF)
        montant_reduction=reduction_usd,     # réduction en USD
        reste_a_payer=max(Decimal('0.00'), nouveau_reste_usd),  # reste en USD
        devise=devise,
        caissier=request.user,
        date_paiement=timezone.now(),
      )

      messages.success(request, "Paiement enregistré avec succès.")
      return redirect('historique_paiements', patient_id=consultation.triage.patient.id)

    except Exception as e:
      messages.error(request, f"Une erreur technique est survenue : {str(e)}")
      return redirect('encaisser_examens', consultation_id=consultation.id)

  # ------------------------------------------------
  # 6. Rôle et affichage
  # ------------------------------------------------
  role = Fonction.objects.filter(userKey=request.user).first()
  fonctionKey = role.fonctionKey.roleName if role else None

  context = {
    'consultation': consultation,
    'reste_a_payer_usd': reste_a_payer_usd,
    'reste_a_payer_cdf': reste_a_payer_cdf,
    'taux': taux,
    'fonctionKey': fonctionKey,
    'examens': examens,
    'total_prescrit': total_prescrit,

    # CHANGEMENT : pour afficher campagne / hors campagne
    'examens_affiches': examens_affiches,
    'campagne_nom': (
      campagne_patient.nom
      if campagne_patient
      else None
    ),
  }
  return render(request, 'back-end/caisse/encaisser_examens.html', context)
# 35
# ==================================================================================================
# RECEPTIONNISTE PAIEMENT DES EXAM
# ==================================================================================================
@login_required
def liste_attente_caisse(request):
  from django.db.models import Sum, F, Value, DecimalField, Q
  from django.db.models.functions import Coalesce
  from decimal import Decimal

  from .models import (
    Consultation,
    Fonction,
    ConfigurationHopital,
    CampagnePrestation
  )

  # Paiements qui ne concernent PAS les examens
  # (on ne les compte pas pour les patients de campagne)
  SERVICES_NON_EXAMENS = ['CAMPAGNE', 'FICHE', 'CONSULTATION']

  # ------------------------------------------------
  # 1. Récupération du taux de conversion
  # ------------------------------------------------
  taux = ConfigurationHopital.get_taux()  # 1 USD = X CDF

  # ------------------------------------------------
  # 2. Récupère TOUTES les consultations
  #    (les plus récentes en premier)
  # ------------------------------------------------
  toutes_consultations = (
    Consultation.objects
    .select_related(
      'triage__patient',
      'triage__patient__campagne'
    )
    .order_by('-date_creation', '-id')
  )

  # ------------------------------------------------
  # 3. Filtrage manuel en Python
  # ------------------------------------------------
  consultations_a_payer = []

  for consultation in toutes_consultations:

    campagne_patient = consultation.triage.patient.campagne

    # ----------------------------------------------
    # Prestations incluses dans la campagne du patient
    # (elles ne se paient pas à la caisse)
    # ----------------------------------------------
    prestations_campagne_ids = set()

    if campagne_patient:

      prestations_campagne_ids = set(
        CampagnePrestation.objects.filter(
          campagne=campagne_patient,
          actif=True
        ).values_list('prestation_id', flat=True)
      )

    # ----------------------------------------------
    # Liste des examens pour l'affichage
    # + total à payer (examens hors campagne seulement)
    # ----------------------------------------------
    tous_les_examens = (
      consultation.examens
      .select_related('prestation')
      .all()
    )

    examens_affiches = []
    total_a_payer = Decimal('0.00')
    nombre_examens_payants = 0

    for examen in tous_les_examens:

      # Cet examen est-il inclus dans la campagne ?
      est_campagne = (
        examen.prestation_id in prestations_campagne_ids
      )

      examens_affiches.append({
        'libelle': examen.prestation.libelle,
        'est_campagne': est_campagne,
        'campagne_nom': (
          campagne_patient.nom
          if est_campagne
          else None
        ),
      })

      # Seuls les examens hors campagne sont à payer
      if (
        examen.statut in ['EN_ATTENTE', 'TERMINE']
        and not est_campagne
      ):

        total_a_payer += (
          (examen.prestation.prix or Decimal('0.00'))
          * (examen.quantite or 1)
        )

        nombre_examens_payants += 1

    # Aucun examen à payer pour cette consultation
    if nombre_examens_payants == 0:
      continue

    # ----------------------------------------------
    # Total déjà payé RAMENÉ EN USD
    # ----------------------------------------------
    total_deja_paye_usd = Decimal('0.00')

    for p in consultation.paiements.all():

      # Patient de campagne : on ignore les paiements
      # qui ne sont pas des paiements d'examens
      if campagne_patient and p.service in SERVICES_NON_EXAMENS:
        continue

      if p.devise == 'CDF':
        # Convertir CDF -> USD
        total_deja_paye_usd += (
          (p.montant_verse or Decimal('0.00')) / taux
        )
      else:
        # Déjà en USD
        total_deja_paye_usd += (
          p.montant_verse or Decimal('0.00')
        )

      # Réductions toujours en USD
      total_deja_paye_usd += (
        p.montant_reduction or Decimal('0.00')
      )

    reste_a_payer_usd = total_a_payer - total_deja_paye_usd

    if reste_a_payer_usd > Decimal('0.00'):
      # Ajoute les attributs dynamiques
      consultation.total_a_payer = total_a_payer
      consultation.total_deja_paye = total_deja_paye_usd
      consultation.reste_a_payer = reste_a_payer_usd

      # NOUVEAU : informations pour le HTML
      consultation.examens_affiches = examens_affiches
      consultation.campagne_nom = (
        campagne_patient.nom
        if campagne_patient
        else None
      )

      consultations_a_payer.append(consultation)

  # ------------------------------------------------
  # 4. Tri : date la plus récente en premier
  # ------------------------------------------------
  consultations_a_payer.sort(
    key=lambda c: (c.date_creation, c.id),
    reverse=True
  )

  # ------------------------------------------------
  # 5. Gestion de la recherche
  # ------------------------------------------------
  query = request.GET.get('q', '')

  if query:
    consultations_a_payer = [
      c for c in consultations_a_payer
      if (
        query.lower() in (c.triage.patient.noms or '').lower()
        or query.lower() in (c.triage.patient.code_patient or '').lower()
      )
    ]

  # ------------------------------------------------
  # 6. Gestion des rôles
  # ------------------------------------------------
  role = Fonction.objects.filter(userKey=request.user).first()

  fonctionKey = (
    role.fonctionKey.roleName
    if (role and role.fonctionKey)
    else None
  )

  context = {
    'consultations': consultations_a_payer,
    'fonctionKey': fonctionKey,
    'query': query,
  }

  return render(
    request,
    'back-end/caisse/liste_attente.html',
    context
  )
# 36
# ==================================================================================================
# LISTE DES EXAMENS A FAIRE 
# 
# - examen cote technicien simple ou
# ==================================================================================================

@login_required
def liste_examens_techniques(request):

  # ==========================================================
  # 1. VÉRIFICATION DU RÔLE
  # ==========================================================

  role_user = (
    Fonction.objects
    .select_related('fonctionKey')
    .filter(userKey=request.user)
    .first()
  )

  if not role_user or not role_user.fonctionKey:
    return redirect('dashboard')

  fonctionKey = role_user.fonctionKey.roleName
  nom_role = fonctionKey.lower().strip()

  # ----------------------------------------------------------
  # Catégories que le technicien connecté peut voir
  # ----------------------------------------------------------
  categories_autorisees = []

  if 'labo' in nom_role:
    # Le laborantin voit le labo ET l'échographie
    categories_autorisees = ['LABO', 'ECHO']

  elif 'echo' in nom_role or 'échograph' in nom_role:
    # L'échographe voit seulement l'échographie
    categories_autorisees = ['ECHO']

  elif 'radio' in nom_role:
    # Le radiologue voit seulement la radio
    categories_autorisees = ['RADIO']

  historique_technique = []

  # ==========================================================
  # 2. CONSULTATIONS AVEC EXAMENS (campagne ou médecin)
  # ==========================================================

  if categories_autorisees:

    consultations = (
      Consultation.objects
      .filter(
        examens__prestation__categorie__in=categories_autorisees
      )
      .select_related(
        'triage__patient',
        'triage__patient__campagne',
        'triage__patient__entreprise',
        'medecin'
      )
      .prefetch_related(
        'examens__prestation',
        'triage__patient__campagne__campagne_prestations'
      )
      .distinct()
      .order_by('-date_creation', '-id')
    )

    for cons in consultations:

      patient = cons.triage.patient
      campagne_patient = patient.campagne

      # ------------------------------------------------------
      # 3. PRESTATIONS DE LA CAMPAGNE DU PATIENT
      #    Ces examens sont inclus dans le forfait
      #    de la campagne : pas de paiement à vérifier.
      # ------------------------------------------------------

      prestations_campagne_ids = set()

      if campagne_patient:

        prestations_campagne_ids = {
          ligne.prestation_id
          for ligne in (
            campagne_patient.campagne_prestations.all()
          )
          if ligne.actif
        }

      # ------------------------------------------------------
      # 4. PAIEMENT DU PATIENT
      #    Utile seulement pour les examens HORS campagne
      #    d'un patient SIMPLE.
      #    Les autres types de patients ne sont pas vérifiés.
      # ------------------------------------------------------

      paiement_examen = True

      if patient.type_patient == 'SIMPLE':

        paiement_examen = Paiement.objects.filter(
          patient=patient,
          consultation=cons,
          service__in=[
            'LABO',
            'ECHOGRAPHIE',
            'RADIO',
            'EXAMENS'
          ],
          montant_verse__gt=0
        ).exists()

      # ------------------------------------------------------
      # 5. EXAMENS QUI CONCERNENT LE TECHNICIEN CONNECTÉ
      # ------------------------------------------------------

      examens_filtres = []

      for exam in cons.examens.all():

        categorie = str(
          exam.prestation.categorie
        ).upper()

        # On saute l'examen si sa catégorie n'est pas autorisée
        if categorie not in categories_autorisees:
          continue

        # Cet examen est-il inclus dans la campagne ?
        est_examen_campagne = (
          campagne_patient is not None
          and exam.prestation_id in prestations_campagne_ids
        )

        # Examen hors campagne : le paiement est obligatoire
        # Examen de campagne : aucune vérification
        if not est_examen_campagne and not paiement_examen:
          continue

        examens_filtres.append({
          # Clés existantes conservées
          'id_examen': exam.id,
          'libelle': exam.prestation.libelle,
          'est_deja_fait': exam.statut == 'TERMINE',
          'statut': exam.statut,
          'peut_modifier': True,

          # Informations complémentaires
          'categorie': (
            exam.prestation.get_categorie_display()
          ),
          'quantite': exam.quantite,
          'indication': exam.indication,
          'date_demande': exam.date_demande,

          # Campagne uniquement si cet examen
          # appartient à celle du patient
          'est_examen_campagne': est_examen_campagne,
          'campagne': (
            campagne_patient
            if est_examen_campagne
            else None
          ),
          'campagne_nom': (
            campagne_patient.nom
            if est_examen_campagne
            else None
          ),
        })

      # Aucun examen visible pour ce technicien : on passe
      if not examens_filtres:
        continue

      # ------------------------------------------------------
      # 6. INFORMATIONS DU PATIENT
      # ------------------------------------------------------

      info_pat = {
        'nom': patient.noms,
        'code': patient.code_patient,
        'type': patient.get_type_patient_display(),
        'genre': patient.get_sexe_display(),
        'age': patient.age,
        'info_financiere': None,

        # Campagne directement liée au patient
        'campagne': campagne_patient,
        'campagne_nom': (
          campagne_patient.nom
          if campagne_patient
          else None
        ),
      }

      # Tous les examens affichés sont-ils de la campagne ?
      tous_examens_campagne = all(
        examen['est_examen_campagne']
        for examen in examens_filtres
      )

      if (
        patient.type_patient == 'CONVENTIONNE'
        and patient.entreprise
      ):
        info_pat['info_financiere'] = (
          f"Entreprise: {patient.entreprise.nom}"
        )

      elif patient.type_patient == 'FIDELE':
        info_pat['info_financiere'] = "Patient Fidèle"

      elif patient.type_patient == 'SIMPLE':

        if tous_examens_campagne:
          info_pat['info_financiere'] = (
            "Examens inclus dans la campagne"
          )
        else:
          info_pat['info_financiere'] = (
            "Examen affiché car paiement partiel effectué"
          )

      a_des_examens_en_attente = any(
        not examen['est_deja_fait']
        for examen in examens_filtres
      )

      # ------------------------------------------------------
      # 7. CONSULTATION ENREGISTRÉE PAR LE MÉDECIN
      # ------------------------------------------------------

      historique_technique.append({
        # Clés existantes conservées
        'consultation_id': cons.id,
        'patient': info_pat,
        'examens': examens_filtres,
        'medecin': (
          cons.medecin.username
          if cons.medecin
          else "Généraliste"
        ),
        'tout_traite': not a_des_examens_en_attente,

        # Informations de la consultation
        'date_consultation': cons.date_creation,

        # Campagne du patient pour cette ligne
        'campagne': campagne_patient,
        'campagne_nom': (
          campagne_patient.nom
          if campagne_patient
          else None
        ),
      })

  # ==========================================================
  # 8. AFFICHAGE
  # ==========================================================

  context = {
    'historique_technique': historique_technique,
    'examens_presents': bool(historique_technique),
    'titre_page': "Examens à réaliser",
    'fonctionKey': fonctionKey,
  }

  return render(
    request,
    'back-end/technique/liste_examens_payes.html',
    context
  )


# 37
# ==================================================================================================
# LES TECHNICIENS SAISISSE LE RESULTAT
# ==================================================================================================
import os

@login_required
def saisir_resultats_examens(request, consultation_id):

  # ==========================================================
  # 1. VÉRIFICATION DU RÔLE DU TECHNICIEN
  # ==========================================================

  role_user = Fonction.objects.filter(userKey=request.user).first()

  if not role_user or not role_user.fonctionKey:
    messages.error(request, "Accès refusé.")
    return redirect('dashboard')

  nom_role = role_user.fonctionKey.roleName.lower()
  fonctionKey = role_user.fonctionKey.roleName

  # ----------------------------------------------------------
  # Catégories que ce technicien peut saisir
  # ----------------------------------------------------------
  categories_autorisees = []

  if 'labo' in nom_role or 'laborantin' in nom_role:
    # Le laborantin saisit le labo ET l'échographie
    categories_autorisees = ['LABO', 'ECHO']

  elif 'echo' in nom_role or 'echographe' in nom_role:
    # L'échographe saisit seulement l'échographie
    categories_autorisees = ['ECHO']

  elif 'radio' in nom_role or 'radiologue' in nom_role:
    # Le radiologue saisit seulement la radio
    categories_autorisees = ['RADIO']

  # ==========================================================
  # 2. RÉCUPÉRATION DE LA CONSULTATION
  # ==========================================================

  consultation = get_object_or_404(Consultation, id=consultation_id)

  # ----------------------------------------------------------
  # Le patient vient-il d'une campagne ?
  # ----------------------------------------------------------
  est_campagne = getattr(consultation, 'campagne_id', None) is not None

  # ==========================================================
  # 3. EXAMENS 'EN_ATTENTE' POUR CE RÔLE
  # ==========================================================

  examens_en_attente = (
    consultation.examens
    .filter(statut='EN_ATTENTE')
    .select_related('prestation')
  )

  examens_a_saisir = []

  for exam in examens_en_attente:
    cat = exam.prestation.categorie

    # On garde l'examen si sa catégorie est autorisée
    if cat in categories_autorisees:
      examens_a_saisir.append(exam)

  # Sécurité : si accès forcé alors que rien n'est à saisir
  if not examens_a_saisir:
    messages.error(request, "Aucun examen en attente de saisie pour votre spécialité.")
    return redirect('liste_examens_techniques')

  # ==========================================================
  # 4. TRAITEMENT DU FORMULAIRE (POST)
  # ==========================================================

  if request.method == 'POST':

    # ------------------------------------------------------
    # Le fichier unique (PDF ou Word) avec tous les résultats
    # ------------------------------------------------------
    fichier_global = request.FILES.get('fichier_global')

    # ------------------------------------------------------
    # On vérifie que c'est bien un PDF ou un Word
    # ------------------------------------------------------
    if fichier_global:
      extension = os.path.splitext(fichier_global.name)[1].lower()

      if extension not in ['.pdf', '.doc', '.docx']:
        messages.error(request, "Le fichier doit être un PDF ou un Word (.pdf, .doc, .docx).")
        return redirect('saisir_resultats_examens', consultation_id=consultation.id)

    examens_traites_count = 0

    for exam in examens_a_saisir:
      cle_resultat = f"resultat_{exam.id}"
      texte_resultat = request.POST.get(cle_resultat, "").strip()

      # ----------------------------------------------------
      # Si le technicien a écrit un texte, on le garde
      # ----------------------------------------------------
      if texte_resultat:
        exam.resultat = texte_resultat

      # ----------------------------------------------------
      # Si le technicien a mis un fichier, on le garde
      # ----------------------------------------------------
      if fichier_global:
        exam.fichier_resultat = fichier_global

      # ----------------------------------------------------
      # Si on a un texte OU un fichier, l'examen est terminé
      # ----------------------------------------------------
      if texte_resultat or fichier_global:
        exam.statut = 'TERMINE'
        exam.technicien = request.user
        exam.date_realisation = timezone.now()
        exam.save()
        examens_traites_count += 1

    if examens_traites_count > 0:
      messages.success(
        request,
        f"Les résultats de ({examens_traites_count}) examen(s) pour {consultation.triage.patient.noms} ont été enregistrés."
      )
    else:
      messages.warning(request, "Aucun résultat n'a été saisi.")

    return redirect('liste_examens_techniques')

  # ==========================================================
  # 5. AFFICHAGE
  # ==========================================================

  context = {
    'consultation': consultation,
    'patient': consultation.triage.patient,
    'examens_a_saisir': examens_a_saisir,
    'fonctionKey': fonctionKey,
    'est_campagne': est_campagne
  }

  return render(request, 'back-end/technique/saisir_resultats.html', context)

#
# ==============================================================================================================
# MODIFICATION DES EXAMENS PAR TECHNICIEN (resultat )
# ==============================================================================================================

@login_required
def modifier_resultats_examens(request, consultation_id):

  # ==========================================================
  # 1. VÉRIFICATION DU RÔLE DU TECHNICIEN
  # ==========================================================

  role_user = Fonction.objects.filter(userKey=request.user).first()

  if not role_user or not role_user.fonctionKey:
    messages.error(request, "Accès refusé.")
    return redirect('dashboard')

  nom_role = role_user.fonctionKey.roleName.lower()
  fonctionKey = role_user.fonctionKey.roleName

  # ----------------------------------------------------------
  # Catégories que ce technicien peut modifier
  # ----------------------------------------------------------
  categories_autorisees = []

  if 'labo' in nom_role or 'laborantin' in nom_role:
    # Le laborantin modifie le labo ET l'échographie
    categories_autorisees = ['LABO', 'ECHO']

  elif 'echo' in nom_role or 'echographe' in nom_role:
    # L'échographe modifie seulement l'échographie
    categories_autorisees = ['ECHO']

  elif 'radio' in nom_role or 'radiologue' in nom_role:
    # Le radiologue modifie seulement la radio
    categories_autorisees = ['RADIO']

  # ==========================================================
  # 2. RÉCUPÉRATION DE LA CONSULTATION
  # ==========================================================

  consultation = get_object_or_404(Consultation, id=consultation_id)

  # ----------------------------------------------------------
  # Le patient vient-il d'une campagne ?
  # ----------------------------------------------------------
  est_campagne = getattr(consultation, 'campagne_id', None) is not None

  # ==========================================================
  # 3. TOUS LES EXAMENS (pas seulement EN_ATTENTE) POUR CE RÔLE
  # ==========================================================

  tous_les_examens = consultation.examens.all().select_related('prestation')

  examens_a_modifier = []

  for exam in tous_les_examens:
    cat = exam.prestation.categorie

    # On garde l'examen si sa catégorie est autorisée
    if cat in categories_autorisees:
      examens_a_modifier.append(exam)

  # Sécurité : si aucun examen pour ce rôle
  if not examens_a_modifier:
    messages.error(request, "Aucun examen à modifier pour votre spécialité.")
    return redirect('liste_examens_techniques')

  # ==========================================================
  # 4. TRAITEMENT DU FORMULAIRE (POST)
  # ==========================================================

  if request.method == 'POST':

    # ------------------------------------------------------
    # Le fichier unique (PDF ou Word) avec tous les résultats
    # ------------------------------------------------------
    fichier_global = request.FILES.get('fichier_global')

    # ------------------------------------------------------
    # On vérifie que c'est bien un PDF ou un Word
    # ------------------------------------------------------
    if fichier_global:
      extension = os.path.splitext(fichier_global.name)[1].lower()

      if extension not in ['.pdf', '.doc', '.docx']:
        messages.error(request, "Le fichier doit être un PDF ou un Word (.pdf, .doc, .docx).")
        return redirect('modifier_resultats_examens', consultation_id=consultation.id)

    examens_modifies_count = 0

    for exam in examens_a_modifier:
      cle_resultat = f"resultat_{exam.id}"
      texte_resultat = request.POST.get(cle_resultat, "").strip()

      # ----------------------------------------------------
      # Si le technicien a écrit un texte, on le garde
      # ----------------------------------------------------
      if texte_resultat:
        exam.resultat = texte_resultat

      # ----------------------------------------------------
      # Si le technicien a mis un nouveau fichier, il remplace l'ancien
      # ----------------------------------------------------
      if fichier_global:
        exam.fichier_resultat = fichier_global

      # ----------------------------------------------------
      # Si on a un texte OU un fichier, on enregistre
      # ----------------------------------------------------
      if texte_resultat or fichier_global:
        exam.statut = 'TERMINE'
        exam.technicien = request.user
        exam.date_modification = timezone.now()

        # Vérifie si le champ 'conclusion' existe avant de l'utiliser
        texte_conclusion = request.POST.get(f"conclusion_{exam.id}", "").strip()
        if texte_conclusion and hasattr(exam, 'conclusion'):
          exam.conclusion = texte_conclusion

        exam.save()
        examens_modifies_count += 1

    if examens_modifies_count > 0:
      messages.success(
        request,
        f"Les résultats de ({examens_modifies_count}) examen(s) pour {consultation.triage.patient.noms} ont été modifiés."
      )
    else:
      messages.warning(request, "Aucune modification n'a été enregistrée.")

    return redirect('liste_examens_techniques')

  # ==========================================================
  # 5. AFFICHAGE
  # ==========================================================

  context = {
    'consultation': consultation,
    'patient': consultation.triage.patient,
    'examens_a_modifier': examens_a_modifier,
    'fonctionKey': fonctionKey,
    'est_campagne': est_campagne,
    'titre_page': "Modifier les résultats"
  }

  return render(request, 'back-end/technique/modifier_resultats.html', context)


# 38
# ==================================================================================================
# DOSSIER RESULTAT PATIENT
# ==================================================================================================
@login_required
def dossier_resultats_patient(request, patient_id):
    patient = get_object_or_404(Patient, id=patient_id)
    
    # 1. Récupération de toutes les consultations du patient (de la plus récente à la plus ancienne)
    consultations = Consultation.objects.filter(triage__patient=patient).select_related('medecin').order_by('-date_creation')
    
    historique_consultations_examens = []
    
    for condultation in consultations:
        # 2. Récupération de TOUS les examens liés à CETTE consultation spécifique
        tous_les_examens = condultation.examens.select_related('prestation').all()
        
        # On sépare les examens par catégorie pour un affichage structuré dans le template
        examens_labo = []
        examens_radio = []
        examens_echo = []
        
        for exam in tous_les_examens:
            cat = exam.prestation.categorie
            if cat == 'LABO':
                examens_labo.append(exam)
            elif cat == 'RADIO':
                examens_radio.append(exam)
            elif cat == 'ECHO':
                examens_echo.append(exam)
        
        # On calcule le niveau d'avancement des examens pour cette consultation
        total_examens = tous_les_examens.count()
        examens_termines = tous_les_examens.filter(statut='TERMINE').count()
        
        # Statut global de la fiche d'examen pour le médecin
        if total_examens == 0:
            statut_global = "Aucun examen prescrit"
            classe_badge = "badge-secondary"
        elif examens_termines == total_examens:
            statut_global = "Complet (Tous les résultats sont disponibles)"
            classe_badge = "badge-success"
        elif examens_termines > 0:
            statut_global = f"Incomplet ({examens_termines}/{total_examens} disponible(s))"
            classe_badge = "badge-warning"
        else:
            statut_global = "En attente de réalisation / de paiement"
            classe_badge = "badge-danger"

        # On rassemble les informations de la consultation et ses examens cloisonnés
        historique_consultations_examens.append({
            'consultation': condultation,
            'statut_global': statut_global,
            'classe_badge': classe_badge,
            'labo': examens_labo,
            'radio': examens_radio,
            'echo': examens_echo,
            'a_des_examens': total_examens > 0
        })

    # Récupération du rôle pour la sidebar
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role else None

    context = {
        'patient': patient,
        'historique': historique_consultations_examens,
        'fonctionKey': fonctionKey
    }
    return render(request, 'back-end/medecin/dossier_resultats.html', context)


# 39
# ==================================================================================================
# 
# ==================================================================================================

@login_required
def uniquement_resultats_examens(request, patient_id):
    patient = get_object_or_404(Patient, id=patient_id)
    
    # Récupérer toutes les consultations du patient
    consultations = Consultation.objects.filter(triage__patient=patient).order_by('-date_creation')
    
    historique_resultats = []
    
    for consult in consultations:
        # On prend UNIQUEMENT les examens terminés (avec un résultat saisi)
        examens_termines = consult.examens.filter(statut='TERMINE').select_related('prestation')
        
        if examens_termines.exists():
            historique_resultats.append({
                'consultation': consult,
                'examens': examens_termines
            })
            
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role else None

    context = {
        'patient': patient,
        'historique_resultats': historique_resultats,
        'fonctionKey': fonctionKey
    }
    return render(request, 'back-end/medecin/resultats_bruts.html', context)

# 40
# ==================================================================================================
#  FINANCE DASHBOARD
# ==================================================================================================
@login_required
def dashboard_finance(request):
    # --- GESTION DES DATES --- 
    maintenant = timezone.now()
    
    # Aujourd'hui à minuit (00:00:00)
    debut_aujourdhui = maintenant.replace(hour=0, minute=0, second=0, microsecond=0)
    
    # Début de la semaine (7 jours glissants)
    debut_semaine = debut_aujourdhui - timedelta(days=7)
    
    # Début du mois (Le 1er du mois en cours à 00:00:00)
    debut_mois = debut_aujourdhui.replace(day=1)

    # --- 1. CALCUL DES ENTRÉES GLOBALES (PAIEMENTS - TOUT HISTORIQUE) ---
    total_usd = Paiement.objects.filter(devise='USD').aggregate(total=Sum('montant_verse'))['total'] or 0.00
    total_cdf = Paiement.objects.filter(devise='CDF').aggregate(total=Sum('montant_verse'))['total'] or 0.00

    # --- 2. CALCUL DES SORTIES GLOBALES (DÉPENSES - TOUT HISTORIQUE) ---
    depense_totale_usd = Depense.objects.filter(devise='USD').aggregate(total=Sum('montant'))['total'] or 0.00
    depense_totale_cdf = Depense.objects.filter(devise='CDF').aggregate(total=Sum('montant'))['total'] or 0.00

    # --- 3. CALCUL DU SOLDE RESTANT REEL EN CAISSE ---
    restant_usd = float(total_usd) - float(depense_totale_usd)
    restant_cdf = float(total_cdf) - float(depense_totale_cdf)

    # --- 4. STATISTIQUES DES ENTRÉES PAR PÉRIODES (USD et CDF) ---
    # Aujourd'hui
    recette_aujourdhui_usd = Paiement.objects.filter(date_paiement__gte=debut_aujourdhui, devise='USD').aggregate(total=Sum('montant_verse'))['total'] or 0.00
    recette_aujourdhui_cdf = Paiement.objects.filter(date_paiement__gte=debut_aujourdhui, devise='CDF').aggregate(total=Sum('montant_verse'))['total'] or 0.00

    # Cette Semaine
    recette_semaine_usd = Paiement.objects.filter(date_paiement__gte=debut_semaine, devise='USD').aggregate(total=Sum('montant_verse'))['total'] or 0.00
    recette_semaine_cdf = Paiement.objects.filter(date_paiement__gte=debut_semaine, devise='CDF').aggregate(total=Sum('montant_verse'))['total'] or 0.00

    # Ce Mois
    recette_mois_usd = Paiement.objects.filter(date_paiement__gte=debut_mois, devise='USD').aggregate(total=Sum('montant_verse'))['total'] or 0.00
    recette_mois_cdf = Paiement.objects.filter(date_paiement__gte=debut_mois, devise='CDF').aggregate(total=Sum('montant_verse'))['total'] or 0.00

    # --- 5. CALCUL DES ENTRÉES PAR SERVICE ET PAR DEVISE (TOUT HISTORIQUE) ---
    services_stats = []
    for code, nom_service in Paiement.SERVICES:
        usd_service = Paiement.objects.filter(service=code, devise='USD').aggregate(total=Sum('montant_verse'))['total'] or 0.00
        cdf_service = Paiement.objects.filter(service=code, devise='CDF').aggregate(total=Sum('montant_verse'))['total'] or 0.00
        
        services_stats.append({
            'nom': nom_service,
            'usd': usd_service,
            'cdf': cdf_service
        })

    # --- 6. LISTE DES PAIEMENTS COMPLETS ---
    tous_les_paiements = Paiement.objects.select_related('patient', 'caissier').order_by('-date_paiement')

    # Extraction du rôle pour la sidebar
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role else None

    # --- 7. ENVOI AU TEMPLATE ---
    context = {
        # Entrées globales (Historique total des paiements reçus)
        'total_usd': total_usd,
        'total_cdf': total_cdf,
        
        # Sorties globales (Historique total des dépenses effectuées)
        'depense_totale_usd': depense_totale_usd,
        'depense_totale_cdf': depense_totale_cdf,
        
        # Net physique restant dans le coffre (Entrées - Sorties)
        'restant_usd': restant_usd,
        'restant_cdf': restant_cdf,
        
        # Stats temporelles des entrées : USD
        'aujourdhui_usd': recette_aujourdhui_usd,
        'semaine_usd': recette_semaine_usd,
        'mois_usd': recette_mois_usd,
        
        # Stats temporelles des entrées : CDF
        'aujourdhui_cdf': recette_aujourdhui_cdf,
        'semaine_cdf': recette_semaine_cdf,
        'mois_cdf': recette_mois_cdf,
        
        # Tables et meta
        'services_stats': services_stats,
        'paiements': tous_les_paiements,
        'fonctionKey': fonctionKey,
        'titre_page': "Journal de Caisse & Finances - Moyanoli"
    }
    return render(request, 'back-end/finance/dashboard_finance.html', context)

# ==================================================================================================
# #41 : FINANCE GESTION DE DETTE 
# ==================================================================================================
@login_required
def creer_depense(request):
    # Extraction du rôle pour la sidebar
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role else None

    if request.method == 'POST':
        form = DepenseForm(request.POST)
        if form.is_valid():
            # 1. On crée l'objet en mémoire sans le sauvegarder immédiatement en BDD
            depense = form.save(commit=False)
            # 2. On lui attribue automatiquement l'utilisateur connecté comme auteur
            depense.auteur = request.user
            
            # --- VÉRIFICATION STRICTE DU SOLDE DISPONIBLE ---
            devise_saisie = depense.devise  # USD ou CDF
            
            # On force tout en float pour sécuriser les calculs mathématiques
            montant_demande_float = float(depense.montant)

            # Calcule toutes les entrées (Paiements) pour cette devise
            res_entrees = Paiement.objects.filter(devise=devise_saisie).aggregate(
                total=Coalesce(Sum('montant_verse'), 0, output_field=DecimalField())
            )['total']
            
            # Calcule toutes les sorties (Dépenses) déjà validées pour cette devise
            res_sorties = Depense.objects.filter(devise=devise_saisie).aggregate(
                total=Coalesce(Sum('montant'), 0, output_field=DecimalField())
            )['total']

            # Conversion mathématique brute et sécurisée en float
            total_entrees_float = float(res_entrees) if res_entrees else 0.0
            total_sorties_float = float(res_sorties) if res_sorties else 0.0

            # Calcul du solde en float (Plus aucun risque de conflit)
            solde_disponible_float = total_entrees_float - total_sorties_float

            # Blocage manuel si la somme demandée est supérieure à la caisse
            if montant_demande_float > solde_disponible_float:
                form.add_error(None, f"Opération refusée. Solde de caisse insuffisant en {devise_saisie}. Disponible : {solde_disponible_float:.2f} {devise_saisie}. Montant demandé : {montant_demande_float:.2f} {devise_saisie}.")
            else:
                try:
                    # 3. On force l'exécution du clean() du modèle au cas où d'autres validations existent
                    depense.full_clean()
                    depense.save()
                    
                    # Message de succès et redirection vers la bonne vue de journal
                    messages.success(request, "La dépense a été enregistrée avec succès !")
                    return redirect('dashboard_finance_depense')
                    
                except ValidationError as e:
                    # 4. Si une autre validation du modèle échoue, on récupère l'erreur pour l'afficher
                    if hasattr(e, 'message_dict'):
                        for field, errors in e.message_dict.items():
                            for error in errors:
                                form.add_error(None, error)
                    else:
                        for error in e.messages:
                            form.add_error(None, error)
    else:
        form = DepenseForm()

    context = {
        'form': form,
        'titre_page': "Enregistrer une Sortie de Caisse",
        'fonctionKey': fonctionKey,
    }
    return render(request, 'back-end/finance/creer_depense.html', context)


# ==================================================================================================
# 42 : FINANCE GESTION DE DETTE  JOURNAL
# ==================================================================================================
@login_required
def dashboard_finance_depense(request):
    """
    Tableau de bord financier : Journal des entrées,
    statistiques temporelles et bilan global du coffre (USD / CDF).
    """
    # 1. Gestion du rôle pour la sidebar Moyanoli
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role else None

    # 2. Gestion du temps
    maintenant = timezone.now()
    annee_en_cours = maintenant.year  # 2026
    
    # Début des périodes
    debut_aujourdhui = maintenant.replace(hour=0, minute=0, second=0, microsecond=0)
    debut_semaine = debut_aujourdhui - timezone.timedelta(days=maintenant.weekday())
    debut_mois = maintenant.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    debut_annee = maintenant.replace(month=1, day=1, hour=0, minute=0, second=0, microsecond=0)
    
    # Fin du mois en cours (pour filtrer)
    if maintenant.month == 12:
        fin_mois = maintenant.replace(year=maintenant.year+1, month=1, day=1, hour=0, minute=0, second=0, microsecond=0)
    else:
        fin_mois = maintenant.replace(month=maintenant.month+1, day=1, hour=0, minute=0, second=0, microsecond=0)
    
    # Nom du mois en cours
    noms_mois = [
        'Janvier', 'Février', 'Mars', 'Avril', 'Mai', 'Juin',
        'Juillet', 'Août', 'Septembre', 'Octobre', 'Novembre', 'Décembre'
    ]
    mois_en_cours_nom = noms_mois[maintenant.month - 1]  # "Août"

    zero_decimal = Decimal('0.00')

    # --- ENTRÉES (PAIEMENTS) ---
    paiements_tous = Paiement.objects.all().order_by('-date_paiement')

    # Statistiques temporelles des entrées
    recettes_stats = Paiement.objects.aggregate(
        auj_usd=Coalesce(Sum('montant_verse', filter=Q(date_paiement__gte=debut_aujourdhui, devise='USD')), zero_decimal, output_field=DecimalField()),
        auj_cdf=Coalesce(Sum('montant_verse', filter=Q(date_paiement__gte=debut_aujourdhui, devise='CDF')), zero_decimal, output_field=DecimalField()),
        sem_usd=Coalesce(Sum('montant_verse', filter=Q(date_paiement__gte=debut_semaine, devise='USD')), zero_decimal, output_field=DecimalField()),
        sem_cdf=Coalesce(Sum('montant_verse', filter=Q(date_paiement__gte=debut_semaine, devise='CDF')), zero_decimal, output_field=DecimalField()),
        mois_usd=Coalesce(Sum('montant_verse', filter=Q(date_paiement__gte=debut_mois, date_paiement__lt=fin_mois, devise='USD')), zero_decimal, output_field=DecimalField()),
        mois_cdf=Coalesce(Sum('montant_verse', filter=Q(date_paiement__gte=debut_mois, date_paiement__lt=fin_mois, devise='CDF')), zero_decimal, output_field=DecimalField()),
        annee_usd=Coalesce(Sum('montant_verse', filter=Q(date_paiement__gte=debut_annee, devise='USD')), zero_decimal, output_field=DecimalField()),
        annee_cdf=Coalesce(Sum('montant_verse', filter=Q(date_paiement__gte=debut_annee, devise='CDF')), zero_decimal, output_field=DecimalField()),
    )

    # Totaux globaux des entrées
    total_entrees = Paiement.objects.aggregate(
        usd=Coalesce(Sum('montant_verse', filter=Q(devise='USD')), zero_decimal, output_field=DecimalField()),
        cdf=Coalesce(Sum('montant_verse', filter=Q(devise='CDF')), zero_decimal, output_field=DecimalField())
    )

    # --- SORTIES (DÉPENSES) ---
    total_depenses = Depense.objects.aggregate(
        usd=Coalesce(Sum('montant', filter=Q(devise='USD')), zero_decimal, output_field=DecimalField()),
        cdf=Coalesce(Sum('montant', filter=Q(devise='CDF')), zero_decimal, output_field=DecimalField())
    )

    # --- DÉPENSES PAR PÉRIODE ---
    depenses_stats = Depense.objects.aggregate(
        auj_usd=Coalesce(Sum('montant', filter=Q(date_depense__gte=debut_aujourdhui, devise='USD')), zero_decimal, output_field=DecimalField()),
        auj_cdf=Coalesce(Sum('montant', filter=Q(date_depense__gte=debut_aujourdhui, devise='CDF')), zero_decimal, output_field=DecimalField()),
        sem_usd=Coalesce(Sum('montant', filter=Q(date_depense__gte=debut_semaine, devise='USD')), zero_decimal, output_field=DecimalField()),
        sem_cdf=Coalesce(Sum('montant', filter=Q(date_depense__gte=debut_semaine, devise='CDF')), zero_decimal, output_field=DecimalField()),
        mois_usd=Coalesce(Sum('montant', filter=Q(date_depense__gte=debut_mois, date_depense__lt=fin_mois, devise='USD')), zero_decimal, output_field=DecimalField()),
        mois_cdf=Coalesce(Sum('montant', filter=Q(date_depense__gte=debut_mois, date_depense__lt=fin_mois, devise='CDF')), zero_decimal, output_field=DecimalField()),
        annee_usd=Coalesce(Sum('montant', filter=Q(date_depense__gte=debut_annee, devise='USD')), zero_decimal, output_field=DecimalField()),
        annee_cdf=Coalesce(Sum('montant', filter=Q(date_depense__gte=debut_annee, devise='CDF')), zero_decimal, output_field=DecimalField()),
    )

    # --- SOLDE NET EN COFFRE (AVEC ÉPARGNES) ---
    total_epargnes_actives = CaisseEpargne.objects.filter(
        est_actif=True
    ).aggregate(
        usd=Coalesce(Sum('montant_epargne', filter=Q(devise='USD')), zero_decimal, output_field=DecimalField()),
        cdf=Coalesce(Sum('montant_epargne', filter=Q(devise='CDF')), zero_decimal, output_field=DecimalField())
    )

    # Solde = Entrées - Dépenses - Épargnes
    restant_usd = total_entrees['usd'] - total_depenses['usd'] - total_epargnes_actives['usd']
    restant_cdf = total_entrees['cdf'] - total_depenses['cdf'] - total_epargnes_actives['cdf']

    # --- VENTILATION PAR SERVICE ---
    services_liste = ['FICHE', 'LABO', 'ECHOGRAPHIE', 'RADIO', 'CONSULTATION', 'PHARMACIE']
    services_stats = []
    for s in services_liste:
        s_usd = Paiement.objects.filter(service=s, devise='USD').aggregate(
            t=Coalesce(Sum('montant_verse'), zero_decimal, output_field=DecimalField())
        )['t']
        s_cdf = Paiement.objects.filter(service=s, devise='CDF').aggregate(
            t=Coalesce(Sum('montant_verse'), zero_decimal, output_field=DecimalField())
        )['t']
        services_stats.append({'nom': s, 'usd': s_usd, 'cdf': s_cdf})

    # --- STATISTIQUES PAR MOIS DE L'ANNÉE EN COURS ---
    mois_stats = []
    for i in range(1, 13):  # 1 à 12
        debut_mois_i = maintenant.replace(month=i, day=1, hour=0, minute=0, second=0, microsecond=0)
        if i == 12:
            fin_mois_i = maintenant.replace(year=maintenant.year+1, month=1, day=1, hour=0, minute=0, second=0, microsecond=0)
        else:
            fin_mois_i = maintenant.replace(month=i+1, day=1, hour=0, minute=0, second=0, microsecond=0)
        
        mois_usd = Paiement.objects.filter(
            date_paiement__gte=debut_mois_i,
            date_paiement__lt=fin_mois_i,
            devise='USD'
        ).aggregate(
            t=Coalesce(Sum('montant_verse'), zero_decimal, output_field=DecimalField())
        )['t']
        
        mois_cdf = Paiement.objects.filter(
            date_paiement__gte=debut_mois_i,
            date_paiement__lt=fin_mois_i,
            devise='CDF'
        ).aggregate(
            t=Coalesce(Sum('montant_verse'), zero_decimal, output_field=DecimalField())
        )['t']
        
        depense_mois_usd = Depense.objects.filter(
            date_depense__gte=debut_mois_i,
            date_depense__lt=fin_mois_i,
            devise='USD'
        ).aggregate(
            t=Coalesce(Sum('montant'), zero_decimal, output_field=DecimalField())
        )['t']
        
        depense_mois_cdf = Depense.objects.filter(
            date_depense__gte=debut_mois_i,
            date_depense__lt=fin_mois_i,
            devise='CDF'
        ).aggregate(
            t=Coalesce(Sum('montant'), zero_decimal, output_field=DecimalField())
        )['t']
        
        epargne_mois_usd = CaisseEpargne.objects.filter(
            date_epargne__gte=debut_mois_i,
            date_epargne__lt=fin_mois_i,
            devise='USD',
            est_actif=True
        ).aggregate(
            t=Coalesce(Sum('montant_epargne'), zero_decimal, output_field=DecimalField())
        )['t']
        
        epargne_mois_cdf = CaisseEpargne.objects.filter(
            date_epargne__gte=debut_mois_i,
            date_epargne__lt=fin_mois_i,
            devise='CDF',
            est_actif=True
        ).aggregate(
            t=Coalesce(Sum('montant_epargne'), zero_decimal, output_field=DecimalField())
        )['t']
        
        mois_stats.append({
            'nom': noms_mois[i-1],
            'numero': i,
            'entrees_usd': mois_usd,
            'entrees_cdf': mois_cdf,
            'depenses_usd': depense_mois_usd,
            'depenses_cdf': depense_mois_cdf,
            'epargnes_usd': epargne_mois_usd,
            'epargnes_cdf': epargne_mois_cdf,
            'solde_usd': mois_usd - depense_mois_usd - epargne_mois_usd,
            'solde_cdf': mois_cdf - depense_mois_cdf - epargne_mois_cdf,
        })

    # --- PAIEMENTS FILTRÉS PAR PÉRIODE (pour impression) ---
    paiements_aujourdhui = Paiement.objects.filter(date_paiement__gte=debut_aujourdhui).order_by('-date_paiement')
    paiements_semaine = Paiement.objects.filter(date_paiement__gte=debut_semaine).order_by('-date_paiement')
    paiements_mois = Paiement.objects.filter(date_paiement__gte=debut_mois, date_paiement__lt=fin_mois).order_by('-date_paiement')
    paiements_annee = Paiement.objects.filter(date_paiement__gte=debut_annee).order_by('-date_paiement')

    # --- DÉPENSES FILTRÉES PAR PÉRIODE (pour impression) ---
    depenses_aujourdhui = Depense.objects.filter(date_depense__gte=debut_aujourdhui).order_by('-date_depense')
    depenses_semaine = Depense.objects.filter(date_depense__gte=debut_semaine).order_by('-date_depense')
    depenses_mois = Depense.objects.filter(date_depense__gte=debut_mois, date_depense__lt=fin_mois).order_by('-date_depense')
    depenses_annee = Depense.objects.filter(date_depense__gte=debut_annee).order_by('-date_depense')

    context = {
        'titre_page': "Journal Général de Caisse",
        'fonctionKey': fonctionKey,
        
        # Temps
        'annee_en_cours': annee_en_cours,
        'mois_en_cours_nom': mois_en_cours_nom,
        'mois_en_cours_numero': maintenant.month,
        'date_aujourdhui': maintenant.strftime('%d/%m/%Y'),
        'debut_semaine_str': debut_semaine.strftime('%d/%m/%Y'),
        'debut_mois_str': debut_mois.strftime('%d/%m/%Y'),
        
        # Variables Recettes Temporelles
        'aujourdhui_usd': recettes_stats['auj_usd'],
        'aujourdhui_cdf': recettes_stats['auj_cdf'],
        'semaine_usd': recettes_stats['sem_usd'],
        'semaine_cdf': recettes_stats['sem_cdf'],
        'mois_usd': recettes_stats['mois_usd'],
        'mois_cdf': recettes_stats['mois_cdf'],
        'annee_usd': recettes_stats['annee_usd'],
        'annee_cdf': recettes_stats['annee_cdf'],
        
        # Dépenses par période
        'depense_aujourdhui_usd': depenses_stats['auj_usd'],
        'depense_aujourdhui_cdf': depenses_stats['auj_cdf'],
        'depense_semaine_usd': depenses_stats['sem_usd'],
        'depense_semaine_cdf': depenses_stats['sem_cdf'],
        'depense_mois_usd': depenses_stats['mois_usd'],
        'depense_mois_cdf': depenses_stats['mois_cdf'],
        'depense_annee_usd': depenses_stats['annee_usd'],
        'depense_annee_cdf': depenses_stats['annee_cdf'],
        
        # Variables Bilan Coffre-Fort
        'total_usd': total_entrees['usd'],
        'total_cdf': total_entrees['cdf'],
        'depense_totale_usd': total_depenses['usd'],
        'depense_totale_cdf': total_depenses['cdf'],
        'epargne_totale_usd': total_epargnes_actives['usd'],
        'epargne_totale_cdf': total_epargnes_actives['cdf'],
        'restant_usd': restant_usd,
        'restant_cdf': restant_cdf,
        
        'services_stats': services_stats,
        'mois_stats': mois_stats,
        
        # Listes pour impression
        'paiements': paiements_tous,
        'paiements_aujourdhui': paiements_aujourdhui,
        'paiements_semaine': paiements_semaine,
        'paiements_mois': paiements_mois,
        'paiements_annee': paiements_annee,
        
        'depenses': Paiement.objects.all(),  # Pour affichage général
        'depenses_aujourdhui': depenses_aujourdhui,
        'depenses_semaine': depenses_semaine,
        'depenses_mois': depenses_mois,
        'depenses_annee': depenses_annee,
    }
    
    return render(request, 'back-end/finance/journal_caisse.html', context)
# ==================================================================================================
# 43 : RESULTAT DU LABO RADIO ET ECHO PAR LE MEDECIN
# ==================================================================================================
@login_required
def liste_attente_ordonnance_view(request):

  # ==========================================================
  # 1. TRAITEMENT DU FORMULAIRE (POST)
  # ==========================================================

  if request.method == 'POST' and request.POST.get('action') == 'enregistrer_ordonnance':
    consultation_id = request.POST.get('consultation_id')
    diagnostic = request.POST.get('diagnostic_final')
    type_ord = request.POST.get('type_ordonnance')

    # Données orientation
    destination = request.POST.get('destination')
    observation_orient = request.POST.get('observation_orientation')

    # Données médicaments
    noms = request.POST.getlist('nom_medicament[]')
    posologies = request.POST.getlist('posologie[]')
    durees = request.POST.getlist('duree[]')

    # Récupération de la consultation
    consultation = Consultation.objects.filter(id=consultation_id).first()

    if consultation:
      try:
        with transaction.atomic():

          # A. Mise à jour diagnostic
          consultation.diagnostic_final = diagnostic
          consultation.save()

          # B. Création ordonnance
          ordonnance = Ordonnance.objects.create(
            consultation=consultation,
            type_ordonnance=type_ord
          )

          # C. Création médicaments
          for nom, pos, dur in zip(noms, posologies, durees):
            if nom.strip():
              Medicament.objects.create(
                ordonnance=ordonnance,
                nom=nom,
                posologie=pos,
                duree=dur
              )

          # D. Logique d'orientation et Hospitalisation
          if destination:

            # Gestion spécifique si hospitalisation
            if destination == 'Hospitalisation':
              lit_id = request.POST.get('lit_id')
              date_entree = request.POST.get('date_entree')
              motif_admission = request.POST.get('motif_admission')

              if lit_id:
                Hospitalisation.objects.create(
                  patient=consultation.patient,
                  lit_id=lit_id,
                  date_entree=date_entree if date_entree else timezone.now(),
                  motif_admission=motif_admission if motif_admission else diagnostic,
                  statut='EN_COURS'
                )

            # Enregistrement de l'objet Orientation pour l'historique
            Orientation.objects.create(
              consultation=consultation,
              medecin_orientateur=request.user,
              destination=destination,
              observation=observation_orient,
              est_admis=False
            )

          messages.success(request, "Traitement complet effectué avec succès.")

      except Exception as e:
        messages.error(request, f"Erreur critique : {str(e)}")

    return redirect('liste_attente_medecin')

  # ==========================================================
  # 2. AFFICHAGE DE LA LISTE (GET)
  # ==========================================================

  # Filtre sur examens terminés et optimisation des requêtes
  # 'examens__prestation' charge aussi le nom de chaque examen
  # Les champs resultat et fichier_resultat sont déjà inclus
  # Tri : les plus récents en premier (04/08 avant 01/08)
  consultations_en_attente = (
    Consultation.objects
    .filter(examens__statut='TERMINE')
    .prefetch_related('examens__prestation', 'ordonnance_set')
    .distinct()
    .order_by('-triage__date_prelevement', '-id')
  )

  # Récupération des lits disponibles
  lits_disponibles = Lit.objects.filter(est_occupe=False)

  # Récupération de la fonctionKey pour le contrôle d'accès/menu
  role = Fonction.objects.filter(userKey=request.user).first()
  fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None

  # Rendu final avec tout le contexte nécessaire
  return render(request, 'back-end/medecin/liste_attente.html', {
    'consultations_en_attente': consultations_en_attente,
    'lits_disponibles': lits_disponibles,
    'fonctionKey': fonctionKey,
    'now': timezone.now()
  })

 
# ==================================================================================================
# 44 : RESULTAT HISTORIQUE SOIT LABO , RADIO OU ECHO
# ==================================================================================================
@login_required
def historique_examens_view(request):
    """
    Vue pour afficher l'historique de tous les examens terminés dans Moyanoli avec pagination.
    """
    # 1. Récupération et optimisation du QuerySet de base
    examens_liste = DemandeExamen.objects.filter(
        statut='TERMINE'
    ).select_related(
        'consultation__triage__patient',  # Accès direct aux infos du patient
        'prestation',                     # Accès au prix et libellé de l'examen
        'technicien'                      # Accès à l'utilisateur qui a fait l'examen
    ).prefetch_related(
        'technicien__user_fonction__fonctionKey'  # Récupère la fonction et le rôle associé
    ).order_by('-date_realisation')

    # 2. Configuration de la pagination (ex: 10 examens par page)
    elements_par_page = 10
    paginator = Paginator(examens_liste, elements_par_page)
    
    # 3. Récupération du numéro de la page actuelle depuis l'URL (?page=...)
    page_number = request.GET.get('page')
    
    try:
        historique_examens = paginator.get_page(page_number)
    except PageNotAnInteger:
        # Si le paramètre page n'est pas un entier, on renvoie la première page
        historique_examens = paginator.page(1)
    except EmptyPage:
        # Si la page est hors limites, on renvoie la dernière page de résultats
        historique_examens = paginator.page(paginator.num_pages)

    # 4. Gestion des rôles utilisateur
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role else None

    context = {
        'historique_examens': historique_examens,  # Cet objet contient maintenant les méthodes de pagination (.has_next, etc.)
        'fonctionKey': fonctionKey
    }
    
    return render(request, 'back-end/examens/historique.html', context)

# ==================================================================================================
# 45 : GESTION HOPITALISATION
# ==================================================================================================

# --------------------------------------------------------------------------------------------------
# VUE : Vue principale agissant comme tableau de bord pour piloter les infrastructures physiques.
# FONCTION : Récupère toutes les chambres (avec jointures optimisées), calcule les statistiques 
#            d'occupation globales en temps réel et génère l'affichage du plan des salles.
# --------------------------------------------------------------------------------------------------
@login_required
def dashboard_chambres(request):
    """ Affichage global de la situation des chambres, prix et lits """
    
    # 1. Récupération des chambres avec jointures optimisées
    chambres = Chambre.objects.all().select_related('type_chambre').prefetch_related('lits')

    # 2. Gestion des rôles utilisateur
    role = Fonction.objects.filter(userKey=request.user).select_related('fonctionKey').first()
    fonctionKey = role.fonctionKey.roleName if role else None

    # 3. Statistiques globales en UNE SEULE requête SQL (Agrégation)
    # Cela évite de solliciter la base de données plusieurs fois inutilement.
    stats = Lit.objects.aggregate(
        total_lits=Count('id', filter=Q(est_actif=True)),
        lits_occupes=Count('id', filter=Q(est_occupe=True, est_actif=True)),
        lits_disponibles=Count('id', filter=Q(est_occupe=False, est_actif=True))
    )

    context = {
        'fonctionKey': fonctionKey,
        'chambres': chambres,
        'total_chambres': chambres.filter(est_active=True).count(),
        'total_lits': stats['total_lits'],
        'lits_occupes': stats['lits_occupes'],
        'lits_disponibles': stats['lits_disponibles'],
    }
    
    return render(request, 'back-end/hospitalisation/dashboard_chambres.html', context)


# --------------------------------------------------------------------------------------------------
# VUE : Première étape de la configuration de l'infrastructure de soins.
# FONCTION : Permet d'enregistrer une nouvelle catégorie de tarification ou de destination médicale 
#            (ex: VIP, Soins Intensifs, Pédiatrie) avant de pouvoir y affecter des locaux.
# --------------------------------------------------------------------------------------------------
@login_required
def ajouter_type_chambre(request):
    """ Étape 1 : Enregistrer une catégorie (VIP, Commune, etc.) """
    if request.method == 'POST':
        form = TypeChambreForm(request.POST)
        if form.is_valid():
            type_chambre = form.save()
            messages.success(request, f"Le type de chambre '{type_chambre.libelle}' a été enregistré.")
            # Redirection logique et fluide vers l'étape 2 (Ajout d'une pièce physique)
            return redirect('ajouter_chambre') 
    else:
        form = TypeChambreForm()
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role else None

    return render(request, 'back-end/hospitalisation/type_chambre_form.html', {'form': form , 'fonctionKey':fonctionKey})


# --------------------------------------------------------------------------------------------------
# VUE : Deuxième étape de la configuration de l'infrastructure de soins.
# FONCTION : Gère l'enregistrement des chambres physiques et de leurs prix par nuitée. Elle bloque
#            l'accès et réoriente l'utilisateur vers l'étape 1 si aucune catégorie n'existe en base.
# --------------------------------------------------------------------------------------------------
@login_required
def ajouter_chambre(request):
    """ Étape 2 : Enregistrer une chambre physique """
    # Sécurité métier : Empêche l'enregistrement d'une chambre orpheline sans type associé.
    if not TypeChambre.objects.exists():
        messages.warning(request, "Vous devez d'abord créer un Type de chambre avant d'ajouter une chambre.")
        return redirect('ajouter_type_chambre')

    if request.method == 'POST':
        form = ChambreForm(request.POST)
        if form.is_valid():
            chambre = form.save()
            messages.success(request, f"La chambre {chambre.nom} a été enregistrée.")
            # Redirection logique et fluide vers l'étape 3 (Ajout du mobilier / des lits)
            return redirect('ajouter_lit')
    else:
        form = ChambreForm()
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role else None

    return render(request, 'back-end/hospitalisation/chambre_form.html', {'form': form, 'fonctionKey':fonctionKey})


# --------------------------------------------------------------------------------------------------
# VUE : Troisième et dernière étape de la configuration de l'infrastructure.
# FONCTION : Ajoute les unités d'accueil individuelles (Lits) dans les chambres. Gère la double 
#            possibilité de valider la saisie ou d'enchaîner sur un enregistrement en série.
# --------------------------------------------------------------------------------------------------
@login_required
def ajouter_lit(request):
    """ Étape 3 : Enregistrer un lit dans une chambre """
    # Sécurité métier : Interdit de créer un lit s'il n'y a aucun local physique pour le recevoir.
    if not Chambre.objects.exists():
        messages.warning(request, "Vous devez d'abord créer une chambre avant d'y ajouter des lits.")
        return redirect('ajouter_chambre')

    if request.method == 'POST':
        form = LitForm(request.POST)
        if form.is_valid():
            lit = form.save()
            # CORRECTION : Remplacé .nom_ou_code par .nom_lit
            messages.success(request, f"Le lit '{lit.nom_lit}' a bien été ajouté à la {lit.chambre}.")
            
            # Optimisation UX
            if 'ajouter_autre' in request.POST:
                return redirect('ajouter_lit')
            return redirect('dashboard_chambres')
    else:
        form = LitForm()
    
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None

    return render(request, 'back-end/hospitalisation/lit_form.html', {'form': form , 'fonctionKey':fonctionKey})


# --------------------------------------------------------------------------------------------------
# VUE : Point d'entrée d'action unitaire et asynchrone (ou par redirection directe).
# FONCTION : Permet aux infirmiers ou gestionnaires d'annuler une occupation ou de bloquer temporairement
#            un lit à la volée depuis l'interface visuelle sans passer par un formulaire d'édition complet.
# --------------------------------------------------------------------------------------------------
@login_required
def toggle_statut_lit(request, lit_id):
    """ Action rapide pour occuper/libérer un lit depuis le dashboard """
    lit = get_object_or_404(Lit, id=lit_id)
    # Bascule booléenne de l'état d'occupation du lit
    lit.est_occupe = not lit.est_occupe
    lit.save()
    messages.info(request, f"Le statut du lit {lit.nom_ou_code} a été modifié.")
    return redirect('dashboard_chambres')


# =====================================================================================================
# REDIGE ORDONNANCE
# =====================================================================================================
@login_required
def enregistrer_ordonnance_view(request, triage_id):
    triage = get_object_or_404(SigneVital, id=triage_id)
    consultation = get_object_or_404(Consultation, triage=triage)
    
    # Récupération des examens liés à cette consultation
    examens_termines = DemandeExamen.objects.filter(consultation=consultation, statut='TERMINE')

    if request.method == 'POST':
        form = OrdonnanceForm(request.POST)
        
        # Récupération des listes du formulaire
        noms = request.POST.getlist('nom_medicament[]')
        posologies = request.POST.getlist('posologie[]')
        durees = request.POST.getlist('duree[]')

        if form.is_valid():
            try:
                with transaction.atomic():
                    ordonnance = form.save(commit=False)
                    ordonnance.consultation = consultation
                    ordonnance.save()
                    
                    # Enregistrement des lignes médicaments
                    for n, p, d in zip(noms, posologies, durees):
                        if n.strip():
                            LigneMedicament.objects.create(
                                ordonnance=ordonnance,
                                nom_medicament=n,
                                posologie=p,
                                duree=d
                            )
                    
                    triage.est_consulte = True
                    triage.save()
                    
                    messages.success(request, "Ordonnance enregistrée avec succès !")
                    return redirect('dashboard')
            except Exception as e:
                messages.error(request, f"Erreur base de données : {e}")
        else:
            messages.error(request, "Formulaire invalide.")

    return render(request, 'back-end/medecin/enregistrer_ordonnance.html', {
        'consultation': consultation,
        'examens_termines': examens_termines, # C'est ici que l'info arrive dans le HTML
        'form': OrdonnanceForm()
    })
#
# ===========================================================================================
# LISTE ORDONNANCE COTE MEDECIN
# ============================================================================================
@login_required
def liste_ordonnances_delivrees_view(request):
    """
    Affiche la liste des ordonnances (Modèle Ordonnance) prescrites par le médecin.
    Permet également de stopper un médicament spécifique.
    """
    
    # --- GESTION DES ACTIONS (POST) ---
    if request.method == 'POST':
        action = request.POST.get('action')
        
        # Action pour stopper TOUTE l'ordonnance ou un médicament
        if action == 'stopper_medicament':
            ligne_id = request.POST.get('ligne_id')
            motif = request.POST.get('motif_arret', 'Arrêté par le médecin')
            
            if ligne_id and ligne_id.isdigit():
                ligne = LigneMedicament.objects.filter(id=int(ligne_id)).first()
                if ligne:
                    ligne.statut = 'STOPPE'
                    ligne.motif_arret = motif
                    ligne.date_modification = timezone.now()
                    ligne.save()
                    messages.warning(request, f"Le médicament '{ligne.nom_medicament}' a été stoppé.")
            return redirect(request.path_info)

    # --- REQUÊTE GET : AFFICHAGE DEPUIS LE MODÈLE ORDONNANCE ---
    # On récupère toutes les ordonnances avec le patient lié, et on pré-charge ses médicaments
    ordonnances_medecin = Ordonnance.objects.select_related(
        'consultation__triage__patient'
    ).prefetch_related(
        'medicaments'
    ).order_by('-date_prescrite')

    # Gestion du rôle utilisateur pour la sidebar
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None

    context = {
        'ordonnances_medecin': ordonnances_medecin,
        'fonctionKey': fonctionKey
    }
    
    return render(request, 'back-end/medecin/liste_ordonnances_delivrees.html', context)
#
# ===========================================================================================
# LISTE ORDONNANCE COTE MEDECIN
# ============================================================================================
@login_required
def liste_ordonnances_prescrites_view(request):
    # Récupération optimisée avec le bon related_name 'medicaments'
    ordonnances = Ordonnance.objects.filter(type_ordonnance='DEFINITIVE').select_related(
        'consultation__triage__patient', 
        'consultation__medecin' 
    ).prefetch_related(
        'medicaments', # <--- CORRIGÉ ICI
        'consultation__examens__prestation',
        'consultation__examens__technicien'
    ).order_by('-id')

    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None

    context = {
        'ordonnances': ordonnances, 
        'fonctionKey': fonctionKey
    }
    return render(request, 'back-end/medecin/liste_ordonnances.html', context)

#
# ===========================================================================================
# HOSPITALISE PATIENT 
# ============================================================================================
@login_required
def admettre_patient(request):
    # Récupération du rôle pour le contexte (optimisation : on évite la requête si user n'est pas authentifié)
    fonctionKey = None
    if request.user.is_authenticated:
        role = Fonction.objects.filter(userKey=request.user).first()
        if role and role.fonctionKey:
            fonctionKey = role.fonctionKey.roleName

    if request.method == 'POST':
        form = HospitalisationForm(request.POST)
        if form.is_valid():
            patient = form.cleaned_data.get('patient')
            
            # Vérification de sécurité : le patient a-t-il payé sa fiche ?
            if not patient.fiche_payee:
                messages.error(request, "Impossible d'admettre ce patient : fiche non payée.")
                return render(request, 'back-end/hospitalisation/admettre.html', {
                    'form': form, 
                    'fonctionKey': fonctionKey
                })

            # Sauvegarde
            try:
                hospitalisation = form.save()
                messages.success(request, "Admission réussie et lit réservé.")
                return redirect('liste_hospitalisations')
            except Exception as e:
                messages.error(request, f"Une erreur est survenue lors de l'enregistrement : {str(e)}")
        else:
            messages.error(request, "Erreur lors de l'admission. Veuillez vérifier les champs du formulaire.")
    else:
        form = HospitalisationForm()

    return render(request, 'back-end/hospitalisation/admettre.html', {
        'form': form, 
        'fonctionKey': fonctionKey
    })

#
# ===========================================================================================
# LISTE DES PATIENT HOSPITALISE
# ============================================================================================
@login_required
def liste_hospitalisations(request):
    # 1. Requête optimisée (avec prefetch_related pour charger les paiements en une seule fois)
    # Cela permet d'accéder à hosp.get_reste_a_payer() sans ralentir la page.
    hospitalisations = Hospitalisation.objects.select_related(
        'patient', 
        'lit__chambre__type_chambre'
    ).prefetch_related('paiements').order_by('-date_entree')

    # 2. Gestion de vos rôles (votre logique d'origine)
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None

    # 3. Rendu avec toutes les informations nécessaires
    return render(request, 'back-end/hospitalisation/liste_hospitalisations.html', {
        'hospitalisations': hospitalisations,
        'fonctionKey': fonctionKey
    })
#
# =====================================================================================================
# PAIEMENT DE L'HOSPITALISATION
# =====================================================================================================
@login_required
def enregistrer_paiement_hospitalisation(request, hosp_id):
    hosp = get_object_or_404(Hospitalisation, id=hosp_id)
    
    # Vérification : Le patient est-il déjà sorti ?
    if hosp.statut != 'EN_COURS':
        messages.warning(request, "Cette hospitalisation est déjà clôturée ou annulée.")
        return redirect('liste_hospitalisations')

    if request.method == 'POST':
        try:
            # 1. Récupération et conversion sécurisée des données
            try:
                montant_brut = Decimal(request.POST.get('montant_verse', '0'))
                reduction = Decimal(request.POST.get('montant_reduction', '0'))
            except (InvalidOperation, ValueError):
                messages.error(request, "Veuillez saisir des montants valides.")
                return redirect('payer_hospitalisation', hosp_id=hosp.id)

            # Vérification : Paiement inutile
            if montant_brut < 0 or reduction < 0:
                messages.error(request, "Les montants ne peuvent pas être négatifs.")
                return redirect('payer_hospitalisation', hosp_id=hosp.id)
            
            if montant_brut == 0 and reduction == 0:
                messages.error(request, "Veuillez saisir un montant ou une réduction.")
                return redirect('payer_hospitalisation', hosp_id=hosp.id)

            devise = request.POST.get('devise', 'USD')
            
            # 2. Conversion en USD
            montant_verse_usd = montant_brut
            reduction_usd = reduction
            if devise == 'CDF':
                taux = ConfigurationHopital.get_taux() 
                if not taux or taux <= 0:
                    raise ValueError("Taux de change non configuré ou invalide.")
                montant_verse_usd = montant_brut / Decimal(str(taux))
                reduction_usd = reduction / Decimal(str(taux))
            
            # 3. Vérification du solde
            reste_actuel = hosp.get_reste_a_payer()
            total_paye_ce_coup_ci = montant_verse_usd + reduction_usd
            
            if total_paye_ce_coup_ci > (reste_actuel + Decimal('0.01')):
                messages.error(request, f"Le montant saisi dépasse le solde restant ({reste_actuel:.2f} USD).")
                return redirect('payer_hospitalisation', hosp_id=hosp.id)
            
            # 4. Enregistrement
            Paiement.objects.create(
                hospitalisation=hosp,
                patient=hosp.patient,
                service='HOSPITALISATION',
                montant_verse=montant_verse_usd,
                montant_reduction=reduction_usd,
                devise=devise,
                caissier=request.user
            )
            
            # 5. Logique de libération (Automatisation)
            nouveau_reste = hosp.get_reste_a_payer()
            if nouveau_reste <= 0:
                hosp.statut = 'TERMINE'
                hosp.date_sortie = timezone.now()
                hosp.est_payee = True
                hosp.save() # Le save() déclenche la libération du lit via le modèle
                messages.success(request, "Paiement complet : Patient libéré, lit disponible.")
            else:
                messages.success(request, "Paiement partiel enregistré avec succès.")

            return redirect('liste_hospitalisations')
            
        except Exception as e:
            messages.error(request, f"Erreur critique lors du paiement : {str(e)}")
            return redirect('payer_hospitalisation', hosp_id=hosp.id)

    # 6. Récupération des informations pour le template (GET)
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None
    
    return render(request, 'back-end/hospitalisation/paiement_hosp.html', {
        'hosp': hosp, 
        'reste_a_payer': hosp.get_reste_a_payer(),
        'fonctionKey': fonctionKey
    })





#
# ===========================================================================================
# DOSSIER MEDICALE
# ============================================================================================
@login_required
def dossier_medical_complet(request, patient_id):
    patient = get_object_or_404(Patient, id=patient_id)
    
    if not patient.fiche_payee:
        messages.error(request, "Accès refusé.")
        return redirect('liste_patients')
    
    # Consultations
    historique_consultations = Consultation.objects.filter(
        triage__patient=patient
    ).order_by('-date_creation').prefetch_related(
        'examens__prestation', 
        'ordonnance_set__medicaments'
    ).select_related('triage', 'medecin')
    
    # Hospitalisations (on retire le prefetch qui causait l'erreur)
    hospitalisations = Hospitalisation.objects.filter(patient=patient).order_by('-date_entree')
    
    # Signes vitaux (on s'assure que 'infirmier' existe ou on le retire)
    signes_vitaux = SigneVital.objects.filter(patient=patient).order_by('-date_prelevement')
    
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None

    context = {
        'patient': patient,
        'consultations': historique_consultations,
        'hospitalisations': hospitalisations,
        'signes_vitaux': signes_vitaux,
        'fonctionKey':fonctionKey
    }
    
    return render(request, 'back-end/patient/dossier_medical.html', context)


#
# ===========================================================================================
# DETAIL HOSPITALIERE
# ============================================================================================
@login_required
def detail_hospitalisation(request, pk):
    """
    Détail d'une hospitalisation :
    - Ordonnances associées au patient
    - Kardex (médicaments, posologie, voie, administrations)
    - Suivis infirmiers (SuiviQuotidien) et médicaux (SuiviJournalier), avec pagination
    - Sorties de pharmacie pour ce patient (pour calcul et future facturation)
    """
    # 1. Récupération de l'hospitalisation avec relations optimisées
    hosp = get_object_or_404(
        Hospitalisation.objects.select_related('patient', 'lit__chambre__type_chambre'),
        pk=pk
    )

    # --- LOGIQUE DE CALENDRIER ---
    # On commence à la date d'entrée et on va jusqu'à DEMAIN
    date_debut = hosp.date_entree.date()
    demain = timezone.now().date() + timedelta(days=1)

    jours = []
    curr = date_debut
    while curr <= demain:
        jours.append(curr)
        curr += timedelta(days=1)
    # -----------------------------

    # 2. Récupération des ordonnances du patient
    ordonnances = Ordonnance.objects.filter(
        consultation__triage__patient=hosp.patient
    ).prefetch_related('medicaments').order_by('-date_prescrite')

    # 3. Préparation du Kardex
    kardex_items = Kardex.objects.filter(
        hospitalisation=hosp
    ).prefetch_related('administrations').order_by('-id')

    kardex_data = []
    for item in kardex_items:
        admins = {a.date_admin: a for a in item.administrations.all()}
        row = {
            'id': item.id,
            'medicament': item.medicament,
            'posologie': item.posologie,
            'voie': getattr(item, 'voie', ''),  # ex: orale, IV
            'est_actif': item.est_actif,
            'cellules': [
                {
                    'date': jour,
                    'admin': admins.get(jour),  # peut être None
                }
                for jour in jours
            ],
        }
        kardex_data.append(row)

    # 4. Suivis infirmier (SuiviQuotidien)
    suivis_infirmier = hosp.suivis_journaliers.all()  # related_name de SuiviQuotidien

    # 4bis. Suivis médecin (SuiviJournalier)
    suivis_medecin = hosp.suivis_journalier_medecin.all()  # related_name de SuiviJournalier

    # 4ter. Fusion des deux dans une liste homogène pour le template
    historiques = []

    for s in suivis_infirmier:
        historiques.append({
            'date_suivi': s.date_suivi,
            'ta': s.ta,
            'pouls': s.pouls,
            'temp': s.temp,
            'etat_general': s.etat_general,
            'soins_effectues': s.soins_effectues,
            'auteur': s.infirmier,
        })

    for s in suivis_medecin:
        historiques.append({
            'date_suivi': s.date_suivi,
            'ta': None,
            'pouls': None,
            'temp': None,
            'etat_general': s.commentaire,  # évolution clinique
            'soins_effectues': '',
            'auteur': s.auteur,
        })

    # Trier par date décroissante
    historiques_sorted = sorted(historiques, key=lambda x: x['date_suivi'], reverse=True)

    # Pagination
    paginator = Paginator(historiques_sorted, 5)  # 5 suivis par page
    page_number = request.GET.get('page')
    suivis = paginator.get_page(page_number)

    # 5. Gestion des rôles (fonctionKey)
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName.lower() if role and role.fonctionKey else None

    # 6. Sorties de pharmacie pour cette hospitalisation
    #    (pour affichage et futur calcul de facture)
    sorties = hosp.sorties_pharmacie.select_related('lot__produit').order_by('-date_sortie')

    # Agrégat par médicament (optionnel, pour un récap)
    recap_sorties = (
        hosp.sorties_pharmacie
        .values('lot__produit__nom', 'lot__produit__dosage')
        .annotate(total_quantite=Sum('quantite_vendue'))
        .order_by('lot__produit__nom')
    )

    # 7. Lots disponibles (stock > 0) pour le modal "Sortie de pharmacie"
    lots_dispos = LotPharmacie.objects.filter(
        quantite_actuelle__gt=0
    ).select_related('produit').order_by('produit__nom', 'date_peremption')

    # 8. Rendu final
    return render(request, 'back-end/hospitalisation/detail.html', {
        'hosp': hosp,
        'ordonnances': ordonnances,
        'kardex_data': kardex_data,
        'suivis': suivis,          # liste de dicts paginée (infirmier + médecin)
        'fonctionKey': fonctionKey,
        'jours': jours,
        'sorties': sorties,        # toutes les sorties pour cette hospitalisation
        'recap_sorties': recap_sorties,  # récap par médicament
        'lots_dispos': lots_dispos,      # pour le modal de sortie de pharmacie
    })


# ===========================================================================================
# suivi hospitalisation medecin rapport jounaliere 
# ==========================================================================================

@login_required
def ajouter_suivi_medecin(request, hosp_id):
    """
    Vue dédiée au médecin pour ajouter une évolution clinique
    (sans saisie de signes vitaux).
    """
    hosp = get_object_or_404(Hospitalisation, id=hosp_id)

    # Sécurité : seul médecin ou admin
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName.lower() if role and role.fonctionKey else ""

    if fonctionKey not in ['medecin', 'admin']:
        messages.error(request, "Vous n'êtes pas autorisé à saisir une évolution clinique.")
        return redirect('detail_hospitalisation', pk=hosp.id)

    if request.method == 'POST':
        etat_general = request.POST.get('etat_general_medecin', '').strip()

        if not etat_general:
            messages.error(request, "Veuillez saisir l'évolution clinique.")
            return redirect('detail_hospitalisation', pk=hosp.id)

        # Création du suivi médical : uniquement commentaire
        SuiviJournalier.objects.create(
            hospitalisation=hosp,
            date_suivi=timezone.now(),
            commentaire=etat_general,
            auteur=request.user,
        )

        messages.success(request, "Évolution clinique enregistrée avec succès.")
        return redirect('detail_hospitalisation', pk=hosp.id)

    # Si GET, on redirige simplement vers le détail
    return redirect('detail_hospitalisation', pk=hosp.id)
# ===========================================================================================
# SORTIE DE MEDICAMENT PAR INFIRMIER PATIENT HOSPITALISE 
# ==========================================================================================
@login_required
def ajouter_sortie_pour_hospitalisation(request, hosp_id):
    """
    Permet à l'infirmier (ou admin) de sortir des médicaments du stock
    pour un patient hospitalisé. Le stock est décrémente immédiatement.
    La facturation sera faite plus tard via le paiement.
    """
    hosp = get_object_or_404(Hospitalisation, id=hosp_id)

    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName.lower() if role and role.fonctionKey else ""

    if fonctionKey not in ['infirmier', 'admin']:
        messages.error(request, "Vous n'êtes pas autorisé à effectuer une sortie de pharmacie.")
        return redirect('detail_hospitalisation', pk=hosp.id)

    if request.method == 'POST':
        lot_id = request.POST.get('lot')
        quantite = request.POST.get('quantite')

        if not lot_id or not quantite:
            messages.error(request, "Veuillez renseigner le lot et la quantité.")
            return redirect('detail_hospitalisation', pk=hosp.id)

        try:
            quantite = int(quantite)
            if quantite <= 0:
                raise ValueError()
        except ValueError:
            messages.error(request, "La quantité doit être un nombre entier positif.")
            return redirect('detail_hospitalisation', pk=hosp.id)

        lot = get_object_or_404(LotPharmacie, id=lot_id)

        # Optionnel : vérifier que le lot a assez de stock avant de créer l'objet
        if lot.quantite_actuelle < quantite:
            messages.error(request, f"Stock insuffisant pour ce lot. Disponible : {lot.quantite_actuelle}")
            return redirect('detail_hospitalisation', pk=hosp.id)

        with transaction.atomic():
            SortiePharmacie.objects.create(
                lot=lot,
                quantite_vendue=quantite,
                hospitalisation=hosp,
                vendu_par=request.user,
                # paiement laissé à None pour l'instant
            )

        messages.success(request, "Sortie de pharmacie enregistrée avec succès.")
        return redirect('detail_hospitalisation', pk=hosp.id)

    return redirect('detail_hospitalisation', pk=hosp.id)


# ===========================================================================================

def changer_statut_kardex(request, kardex_id):
    if request.method == 'POST':
        item = get_object_or_404(Kardex, id=kardex_id)
        # Bascule entre True et False
        item.est_actif = not item.est_actif 
        item.save()
        # Redirection vers la même page de détail
        return redirect('detail_hospitalisation', pk=item.hospitalisation.id)
    return redirect('liste_hospitalisations')

#
# ===========================================================================================
# ADD SUIVI PAR L'INFIRMIER  
# ============================================================================================
@login_required
def ajouter_suivi(request, pk):
    # 1. Vérification des droits d'accès
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None
    
    # Redirection immédiate si non autorisé
    if fonctionKey not in ['infirmier', 'medecin', 'admin']:
        messages.error(request, "Accès refusé : vous n'êtes pas autorisé à modifier le suivi.")
        return redirect('detail_hospitalisation', pk=pk)

    if request.method == 'POST':
        # 2. Récupération de l'hospitalisation
        hosp = get_object_or_404(Hospitalisation, pk=pk)
        
        # 3. Récupération des données du formulaire
        ta_val = request.POST.get('ta')
        pouls_val = request.POST.get('pouls')
        temp_val = request.POST.get('temp')
        etat = request.POST.get('etat_general')
        soins = request.POST.get('soins_effectues', '')
        
        # 4. Validation des champs obligatoires
        if all([ta_val, pouls_val, temp_val, etat]):
            try:
                # Création d'une synthèse textuelle
                synthese = f"TA: {ta_val} | Pouls: {pouls_val} | Temp: {temp_val}°C"
                
                # 5. Enregistrement dans les champs dédiés
                SuiviQuotidien.objects.create(
                    hospitalisation=hosp,
                    infirmier=request.user,
                    ta=ta_val,
                    pouls=pouls_val,
                    temp=temp_val,
                    etat_general=etat,
                    constantes_du_jour=synthese,
                    soins_effectues=soins
                )
                
                messages.success(request, "Le suivi quotidien a été enregistré avec succès.")
                
            except Exception as e:
                messages.error(request, f"Une erreur technique est survenue : {e}")
        else:
            messages.error(request, "Erreur : Veuillez remplir tous les champs obligatoires (TA, Pouls, Temp, État).")
            
        # Redirection finale après traitement du POST
        return redirect('detail_hospitalisation', pk=pk)
    
    # Redirection si la méthode n'est pas POST
    return redirect('detail_hospitalisation', pk=pk)

#
# ============================================================================================
# KARDEX (FICHE DE TRAITEMENT)
# ============================================================================================
@login_required
def ajouter_kardex(request, hosp_id):
    hosp = get_object_or_404(Hospitalisation, id=hosp_id)
    
    if not hosp.est_actif:
        messages.error(request, "Impossible d'ajouter un traitement : hospitalisation terminée.")
        return redirect('detail_hospitalisation', pk=hosp.id)
    
    if request.method == 'POST':
        medicament = request.POST.get('medicament')
        posologie = request.POST.get('posologie')
        voie = request.POST.get('voie')
        
        if medicament and posologie:
            with transaction.atomic(): # Assure que tout est créé ou rien
                nouveau_kardex = Kardex.objects.create(
                    hospitalisation=hosp,
                    medicament=medicament,
                    posologie=posologie,
                    voie_administration=voie,
                    est_actif=True
                )
                
                # Création de l'administration initiale
                AdministrationKardex.objects.create(
                    kardex=nouveau_kardex,
                    date_admin=timezone.now().date(),
                    matin=False, midi=False, soir=False # Initialisé à False
                )
            messages.success(request, "Médicament ajouté au Kardex.")
        else:
            messages.warning(request, "Champs manquants.")
            
    return redirect('detail_hospitalisation', pk=hosp.id)

#
# ========================================================================================
# ADMINISTRE LE KARDEX
# ========================================================================================
@login_required
def marquer_administration(request, kardex_id):
    if request.method == 'POST':
        # 1. Récupérer le médicament concerné
        kardex_item = get_object_or_404(Kardex, id=kardex_id)
        
        # 2. Récupérer la date envoyée par le formulaire (depuis le champ hidden)
        date_str = request.POST.get('date_cible')
        try:
            date_cible = datetime.strptime(date_str, '%Y-%m-%d').date()
        except (ValueError, TypeError):
            return redirect('detail_hospitalisation', pk=kardex_item.hospitalisation.id)

        # 3. Créer ou récupérer l'enregistrement pour ce jour précis
        # get_or_create s'occupe de créer une nouvelle ligne s'il n'en trouve pas
        admin, created = AdministrationKardex.objects.get_or_create(
            kardex=kardex_item,
            date_admin=date_cible
        )
        
        # 4. Mettre à jour les cases (True si coché, False sinon)
        admin.matin = 'matin' in request.POST
        admin.midi = 'midi' in request.POST
        admin.soir = 'soir' in request.POST
        admin.save()
        
        # 5. Rediriger vers la page du patient
        return redirect('detail_hospitalisation', pk=kardex_item.hospitalisation.id)
    
    return redirect('liste_hospitalisations')


# 
# ===========================================================================================
#   GESTION DES RENDEZ-VOUS
# ===========================================================================================
@login_required
def creer_rendez_vous(request, hosp_id):
    hosp = get_object_or_404(Hospitalisation, id=hosp_id)
    
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None
    
    if fonctionKey not in ['medecin', 'admin']:
        messages.error(request, "Accès refusé.")
        return redirect('detail_hospitalisation', pk=hosp.id)
    
    if request.method == 'POST':
        date_rdv = request.POST.get('date_rdv')
        motif = request.POST.get('motif')
        note = request.POST.get('note')
        
        if date_rdv and motif:
            # VÉRIFICATION : Le rendez-vous existe-t-il déjà pour cette hospitalisation ?
            if RendezVous.objects.filter(hospitalisation=hosp).exists():
                messages.warning(request, "Un rendez-vous est déjà planifié pour cette hospitalisation.")
                return redirect('creer_ordonnance_sortie', hosp_id=hosp.id)
            
            # Création si aucun rendez-vous n'existe
            RendezVous.objects.create(
                hospitalisation=hosp,
                date_rdv=date_rdv,
                motif=motif,
                note=note,
                enregistre_par=request.user
            )
            messages.success(request, "Rendez-vous enregistré avec succès.")
            return redirect('creer_ordonnance_sortie', hosp_id=hosp.id)
        else:
            messages.error(request, "Veuillez remplir la date et le motif.")
            
    return render(request, 'back-end/hospitalisation/creer_rdv.html', {
        'hosp': hosp,
        'fonctionKey': fonctionKey
    })

#
# ===============================================================================================
# ORDONNANCE DE SORTIE 
# ===============================================================================================
@login_required
def creer_ordonnance_sortie(request, hosp_id):
    hosp = get_object_or_404(Hospitalisation, id=hosp_id)
    if request.method == 'POST':
        # Logique pour sauvegarder l'ordonnance
        ordonnance = Ordonnance.objects.create(
            hospitalisation=hosp,
            type_ordonnance='SORTIE',
            contenu=request.POST.get('contenu')
        )
        return redirect('dossier_patient', hosp_id=hosp.id)

    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None

    return render(request, 'back-end/hospitalisation/creer_ordonnance.html', {'hosp': hosp, 'fonctionKey':fonctionKey})


#
# ===========================================================================================
# LISTE DE RENDEZ-VOUS
# ===========================================================================================
@login_required
def liste_rendez_vous(request):
    # Récupérer tous les rendez-vous futurs ou récents
    rendez_vous = RendezVous.objects.all().order_by('date_rdv')
    
    # On transmet la date actuelle pour comparer dans le template
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None

    return render(request, 'back-end/hospitalisation/liste_rdv.html', {
        'rendez_vous': rendez_vous,
        'maintenant': timezone.now() ,
        'fonctionKey' : fonctionKey
    })

#
# ============================================================================================
# LISTE ORDONNANCE DE SORTIE 
# ============================================================================================
@login_required
def liste_ordonnances_sortie(request):
    # Récupère toutes les ordonnances, en pré-chargeant l'hospitalisation pour optimiser la base
    ordonnances = OrdonnanceSortie.objects.select_related('hospitalisation__patient').all().order_by('-date_creation')
    
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None

    return render(request, 'back-end/hospitalisation/liste_ordonnances_sortie.html', {
        'ordonnances': ordonnances , 
        'fonctionKey' : fonctionKey
    })

#
# ============================================================================================
# MODIFIER KARDEX
# ============================================================================================
@login_required
def update_kardex(request, kardex_id):
    item = get_object_or_404(Kardex, id=kardex_id)
    
    if request.method == 'POST':
        # Si c'est le bouton STOP qui est cliqué
        if 'stop_traitement' in request.POST:
            item.est_actif = False
            item.save()
        # Sinon, c'est la mise à jour des cases à cocher
        else:
            item.matin = 'matin' in request.POST
            item.midi = 'midi' in request.POST
            item.soir = 'soir' in request.POST
            item.save()
            
    return redirect('detail_hospitalisation', pk=item.hospitalisation.id)

#
# ============================================================================================
# METTRE FIN AU TRAITEMENT
# ============================================================================================
@login_required
def finir_hospitalisation(request, hosp_id):
    if request.method == 'POST':
        hosp = get_object_or_404(Hospitalisation, id=hosp_id)
        
        # On désactive l'hospitalisation
        hosp.est_actif = False
        # Si tu as un champ date_fin dans ton modèle Hospitalisation
        hosp.date_fin = timezone.now() 
        hosp.save()
        
    return redirect('detail_hospitalisation', pk=hosp_id)

#
# ============================================================================================
# IMPRIMER ORDONNANCE 
# ============================================================================================
@login_required
def imprimer_ordonnance(request, ordonnance_id):
    # Récupération de l'ordonnance avec ses relations pré-chargées
    ordonnance = get_object_or_404(
        Ordonnance.objects.select_related(
            'consultation__triage__patient', 
            'consultation__medecin'
        ).prefetch_related(
            'medicaments' # Utilisation du related_name
        ), 
        id=ordonnance_id
    )
    
    context = {'ord': ordonnance}
    return render(request, 'back-end/imprimer/print_ordonnance.html', context)


#
# ===========================================================================================
# CREE UN ORDONNANCE
# ============================================================================================
@login_required
def creer_ordonnance_view(request, consultation_id):
    # 1. Récupération sécurisée de la consultation
    consultation = get_object_or_404(Consultation, id=consultation_id)

    # 2. Traitement du formulaire POST
    if request.method == 'POST':
        diagnostic = request.POST.get('diagnostic_final')
        contenu = request.POST.get('contenu_ordonnance')
        type_ord = request.POST.get('type_ordonnance')
        
        # Listes dynamiques des médicaments
        noms = request.POST.getlist('nom_medicament[]')
        posologies = request.POST.getlist('posologie[]')
        durees = request.POST.getlist('duree[]')

        try:
            with transaction.atomic():
                # Mise à jour du diagnostic
                consultation.diagnostic_final = diagnostic
                consultation.save()
                
                # Création de l'ordonnance
                ordonnance = Ordonnance.objects.create(
                    consultation=consultation,
                    observation=contenu,
                    type_ordonnance=type_ord
                )
                
                # Enregistrement des médicaments
                for nom, pos, dur in zip(noms, posologies, durees):
                    if nom.strip(): # On n'enregistre que si le nom est présent
                        Medicament.objects.create(
                            ordonnance=ordonnance,
                            nom=nom,
                            posologie=pos,
                            duree=dur
                        )
            
            messages.success(request, f"Ordonnance créée pour {consultation.triage.patient.noms}.")
            return redirect('liste_attente_medecin') # Remplacez par votre vrai nom d'URL
            
        except Exception as e:
            messages.error(request, f"Une erreur est survenue : {str(e)}")

    # 3. Affichage du formulaire (GET)

    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None

    return render(request, 'back-end/medecin/creer_ordonnance.html', {'c': consultation, 'fonctionKey': fonctionKey}) 



#
# ======================================================================================
# ENREGISTREMENT DE L'ENTREPRISE
# ======================================================================================
@login_required
def enregistrer_entreprise_view(request):
    if request.method == 'POST':
        form = EntrepriseForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "L'entreprise a été enregistrée avec succès.")
            return redirect('liste_entreprises') # Remplacez par votre URL de redirection
    else:
        form = EntrepriseForm()
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None

    return render(request, 'back-end/entreprise/enregistrer_entreprise.html', {'form': form , 'fonctionKey':fonctionKey})

#
# ======================================================================================
# LISTE DES ENTREPRISES
# ======================================================================================
@login_required
def liste_entreprises_view(request):
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None

    entreprises = Entreprise.objects.all().order_by('-date_enregistrement')
    return render(request, 'back-end/entreprise/liste_entreprises.html', {'entreprises': entreprises, 'fonctionKey':fonctionKey})




#
# ======================================================================================
# MEDECIN ORDONNANCE D'URGENCES
# ======================================================================================
@login_required
def enregistrer_ordonnance_urgence(request, consultation_id):
    # On récupère la consultation par son ID
    consultation = get_object_or_404(Consultation, pk=consultation_id)
    patient = consultation.patient  # grâce à la propriété définie dans ton modèle

    if request.method == 'POST':
        diagnostic = request.POST.get('diagnostic')
        observation = request.POST.get('observation')

        noms = request.POST.getlist('nom')
        posologies = request.POST.getlist('posologie')
        durees = request.POST.getlist('duree')

        with transaction.atomic():
            # Création de l’ordonnance liée à la consultation existante
            ordonnance = Ordonnance.objects.create(
                consultation=consultation,
                type_ordonnance='URGENCE',
                diagnostic=diagnostic,
                observation=observation
            )

            # Ajout des médicaments
            for i in range(len(noms)):
                if noms[i]:
                    Medicament.objects.create(
                        ordonnance=ordonnance,
                        nom=noms[i],
                        posologie=posologies[i],
                        duree=durees[i]
                    )

        # Redirection vers la fiche patient après enregistrement
        #return redirect('detail_patient', pk=patient.pk)

    # Récupération du rôle utilisateur pour l’affichage
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None

    return render(request, 'back-end/medecin/creer_ordonnance_urgence.html', {
        'patient': patient,
        'consultation': consultation,
        'fonctionKey': fonctionKey
    })



#
# ======================================================================================
#  PATIENT PAR LE MEDECIN POUR ORDONNANCE D'URGENCE
# ======================================================================================
@login_required
def liste_patients_urgence(request):
    # 1. On filtre pour ne garder QUE les patients dont fiche_payee est True
    patients = Patient.objects.filter(fiche_payee=True).order_by('-id')
    
    # 2. Récupération du rôle
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None

    # 3. Enrichissement
    for p in patients:
        # Consultation la plus récente
        p.consultation_active = Consultation.objects.filter(
            triage__patient=p
        ).order_by('-date_creation').first()
        
        # Hospitalisation en cours
        p.hosp_en_cours = Hospitalisation.objects.filter(
            patient=p, 
            statut='EN_COURS'
        ).first()

    return render(request, 'back-end/medecin/liste_patients.html', {
        'patients': patients, 
        'fonctionKey': fonctionKey
    })




# 
# ===========================================================================================
# IMPRIMER LES RESULTAT DU TECHNICIEN 
# ===========================================================================================
@login_required
def imprimer_resultat(request, examen_id):
    # On récupère directement l'examen par son ID
    examen = get_object_or_404(DemandeExamen.objects.select_related('consultation__triage__patient', 'prestation', 'technicien'), id=examen_id)
    
    # Comme vous avez besoin de la consultation pour le template, on l'extrait de l'examen
    consultation = examen.consultation
    
    # On met l'examen dans une liste pour conserver la compatibilité avec votre template (qui fait un {% for exam in examens %})
    examens = [examen]
    
    return render(request, 'back-end/medecin/imprimer_resultat.html', {
        'consultation': consultation,
        'examens': examens
    })
# 
# ===========================================================================================
# IMPRIMER LES RESULTAT DU TECHNICIEN TOUT 
# ===========================================================================================
@login_required
def imprimer_consultation(request, consultation_id):
    # On ne récupère que la consultation et ses examens
    consultation = get_object_or_404(
        Consultation.objects.prefetch_related('examens'), 
        id=consultation_id
    )
    
    # On filtre uniquement les examens terminés pour l'affichage
    examens_termines = consultation.examens.filter(statut='TERMINE')
    
    return render(request, 'back-end/medecin/imprimer_consultation.html', {
        'consultation': consultation,
        'examens': examens_termines
    })

# 
# ============================================================================================
# MODIFICATION DES L'ORDONNANCE
# ============================================================================================
@login_required
def modifier_ordonnance_view(request, ordonnance_id):
    # Récupération de l'ordonnance avec ses relations
    ordonnance = get_object_or_404(Ordonnance.objects.select_related('consultation'), id=ordonnance_id)

    if request.method == 'POST':
        # 1. Mise à jour des informations de base
        ordonnance.type_ordonnance = request.POST.get('type_ordonnance')
        ordonnance.observation = request.POST.get('observation')
        ordonnance.save()

        # 2. Mise à jour des médicaments : on supprime les anciens et on recrée
        ordonnance.medicaments.all().delete()
        
        noms = request.POST.getlist('nom_medicament[]')
        posologies = request.POST.getlist('posologie[]')
        durees = request.POST.getlist('duree[]')

        for i in range(len(noms)):
            if noms[i]: # On vérifie que le nom n'est pas vide
                Medicament.objects.create(
                    ordonnance=ordonnance,
                    nom=noms[i],
                    posologie=posologies[i],
                    duree=durees[i]
                )
        
        messages.success(request, "Ordonnance mise à jour avec succès.")
        return redirect('liste_ordonnances') 
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None

    return render(request, 'back-end/medecin/modifier_ordonnance.html', {'ord': ordonnance, 'fonctionKey':fonctionKey})


#
# ====================================================================================================
#  ADMETTRE UNE PATIENTE A LA MATERNITE 
# ====================================================================================================
@login_required
def admettre_maternite(request, patient_id):
    patient = get_object_or_404(Patient, id=patient_id)
    
    # SÉCURITÉ : Vérification stricte du sexe
    if patient.sexe not in ['Feminin', 'F']:
        messages.error(request, "Erreur : Impossible d'admettre un homme en maternité.")
        return redirect('enregistrement_patient')

    # On prépare l'instance (nouveau dossier)
    maternite_instance = Maternite(patient=patient)
    
    if request.method == 'POST':
        form = MaterniteForm(request.POST, instance=maternite_instance)
        if form.is_valid():
            dossier = form.save(commit=False)
            dossier.enregistre_par = request.user
            # Pas de paiement requis ici
            dossier.save()
            
            messages.success(
                request,
                f"Patiente {patient.noms} admise avec succès. "
                "Le paiement du forfait Maternité sera effectué à la caisse."
            )
            # Tu peux rediriger soit vers la liste, soit vers la page de paiement
            return redirect('liste_admissions_maternite')
    else:
        form = MaterniteForm(instance=maternite_instance)
    
    # Récupération du rôle
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None

    return render(request, 'back-end/maternite/admettre.html', {
        'form': form, 
        'patient': patient,
        'fonctionKey': fonctionKey
    })


# 
# ========================================================================================
#  LISTE DE PATIENTES A LA MATERNITES 
# ========================================================================================
@login_required
def liste_admissions_maternite(request):
    admissions = Maternite.objects.all().order_by('-date_admission')

    # Pour chaque admission, calculer le nombre de CPN remplies et non payées
    for admission in admissions:
        # Consultations remplies (prestation définie) et non payées
        admission.cpn_non_payees_count = admission.consultations_prenatales.filter(
            est_payee=False,
            prestation__isnull=False  # ← IMPORTANT : seulement si remplie
        ).count()
        
        # Première consultation remplie et non payée
        admission.first_cpn_non_payee = admission.consultations_prenatales.filter(
            est_payee=False,
            prestation__isnull=False
        ).first()

    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None

    context = {
        'admissions': admissions,
        'segment': 'liste_maternite',
        'fonctionKey': fonctionKey
    }
    return render(request, 'back-end/maternite/liste_maternite.html', context)
#
# ====================================================================================================
# datail de la maternite 
# ====================================================================================================
@login_required
def detail_maternite(request, maternite_id):
    """
    Affiche le détail d'un dossier de maternité avec :
    - les CPN
    - l'accouchement de la grossesse actuelle
    """
    maternite = get_object_or_404(Maternite, pk=maternite_id)
    patient = maternite.patient

    # CPN de ce dossier
    consultations = ConsultationPrenatale.objects.filter(
        dossier_maternite=maternite
    ).order_by('numero_consultation')

    # Dernière consultation médicale de cette patiente (grossesse actuelle)
    derniere_consultation = Consultation.objects.filter(
        triage__patient=patient
    ).order_by('-date_creation').first()

    # Compte-rendu et fiche associés à cette consultation
    compte_rendu = None
    fiche_accouchement = None

    if derniere_consultation:
        try:
            compte_rendu = CompteRenduAccouchement.objects.get(
                consultation=derniere_consultation
            )
            fiche_accouchement = FicheAccouchement.objects.filter(
                consultation=derniere_consultation
            ).first()
        except CompteRenduAccouchement.DoesNotExist:
            compte_rendu = None

    # Statut de paiement du forfait maternité
    accouchement_paye = Paiement.objects.filter(
        dossier_maternite=maternite,
        service='MATERNITE'
    ).exists()

    # Rôle / fonction
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None

    context = {
        'maternite': maternite,
        'consultations': consultations,
        'segment': 'detail_maternite',
        'fonctionKey': fonctionKey,
        'compte_rendu': compte_rendu,
        'fiche_accouchement': fiche_accouchement,
        'accouchement_paye': accouchement_paye,
        'derniere_consultation': derniere_consultation,
    }
    return render(request, 'back-end/maternite/detail_maternite.html', context)
#
# ================================================================================================================
# remplir cpn
# ================================================================================================================
@login_required
def remplir_cpn(request, maternite_id, numero_cpn):
    maternite = get_object_or_404(Maternite, pk=maternite_id)
    
    # Crée ou récupère la consultation
    cpn, created = ConsultationPrenatale.objects.get_or_create(
        dossier_maternite=maternite,
        numero_consultation=numero_cpn,
    )
    
    if request.method == 'POST':
        # Enregistre les données cliniques
        cpn.poids = request.POST.get('poids') or None
        cpn.tension_arterielle = request.POST.get('tension') or None
        cpn.hauteur_uterine = request.POST.get('hauteur') or None
        cpn.bruits_cardiaques_foetaux = request.POST.get('bcf') or None
        cpn.notes = request.POST.get('notes') or None
        cpn.effectue_par = request.user
        
        # Enregistre la prestation
        prestation_id = request.POST.get('prestation')
        if prestation_id:
            cpn.prestation = get_object_or_404(
                Prestation, 
                pk=prestation_id,
                categorie='CONS_MAT',
                actif=True
            )
        
        # SAUVEGARDE → consultation enregistrée dans la BDD
        cpn.save()
        
        return redirect('detail_maternite', maternite_id=maternite.id)
    
    # GET : affiche le formulaire
    prestations = Prestation.objects.filter(
        categorie='CONS_MAT',
        actif=True
    )

    # Gestion de la fonction / rôle de l'utilisateur connecté
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None
    
    context = {
        'cpn': cpn,
        'maternite': maternite,
        'prestations': prestations,
        'fonctionKey': fonctionKey
    }
    return render(request, 'back-end/maternite/remplir_cpn.html', context)

# ==========================================================================================
# cree cpn automatiquement 
# ==========================================================================================
@login_required
def creer_cpn(request, maternite_id):
    """
    Crée automatiquement les 7 consultations prénatales avec des dates différentes.
    """
    from datetime import timedelta
    
    maternite = get_object_or_404(Maternite, pk=maternite_id)
    
    existing_count = maternite.consultations_prenatales.count()
    
    if existing_count == 0:
        # Date de départ : aujourd'hui
        from datetime import date
        date_base = date.today()
        
        # Créer les 7 consultations avec des dates espacées de 4 semaines
        for i in range(1, 8):
            date_prevue = date_base + timedelta(weeks=(i - 1) * 4)
            
            ConsultationPrenatale.objects.create(
                dossier_maternite=maternite,
                numero_consultation=i,
                date_prevue=date_prevue,  # ← Date différente pour chaque CPN
            )
        
        message = "Les 7 consultations prénatales ont été créées avec succès."
    else:
        message = f"Les consultations existent déjà ({existing_count} au total)."
    
    from django.contrib import messages
    messages.success(request, message)
    
    return redirect('detail_maternite', maternite_id=maternite.id)

# ====================================================================================
# paiement du cpn
# ====================================================================================
@login_required
def payer_cpn(request, cpn_id):
    """
    Vue pour la caisse : payer une consultation prénatale spécifique.
    """
    cpn = get_object_or_404(
        ConsultationPrenatale.objects.select_related(
            'prestation', 
            'dossier_maternite__patient'
        ), 
        pk=cpn_id
    )
    
    # Vérifier si déjà payée (solde = 0)
    if cpn.est_payee or cpn.reste_a_payer <= 0:
        messages.warning(request, f"La CPN n°{cpn.numero_consultation} de {cpn.patient.noms} est déjà complètement payée.")
        return redirect('liste_cpn_a_payer')
    
    # Récupérer le prix de la prestation
    prix_base = cpn.prestation.prix if cpn.prestation else Decimal('0.00')
    
    # Calculer ce qui a déjà été payé et le reste
    total_deja_paye = cpn.total_deja_paye
    reste_a_payer = cpn.reste_a_payer
    
    if request.method == 'POST':
        mode_paiement = request.POST.get('mode_paiement', 'espece')
        observations = request.POST.get('observations', '')
        reduction = request.POST.get('reduction', 0)
        motif_reduction = request.POST.get('motif_reduction', '')
        montant_verse = request.POST.get('montant_verse', 0)
        
        # Convertir en Decimal
        try:
            reduction = Decimal(str(reduction)) if reduction else Decimal('0.00')
            montant_verse = Decimal(str(montant_verse)) if montant_verse else Decimal('0.00')
        except (ValueError, TypeError, InvalidOperation):
            messages.error(request, "Montants invalides. Veuillez vérifier les valeurs saisies.")
            return redirect('payer_cpn', cpn_id=cpn_id)
        
        # ==================== VALIDATION (basée sur reste_a_payer, pas prix_base) ====================
        # Vérifier que la réduction n'est pas supérieure au reste à payer
        if reduction > reste_a_payer:
            messages.error(
                request, 
                f"La réduction ({reduction} USD) ne peut pas être supérieure au reste à payer ({reste_a_payer} USD)."
            )
            return redirect('payer_cpn', cpn_id=cpn_id)
        
        # Vérifier que le montant versé + réduction ne dépasse pas le reste à payer
        total_paye = montant_verse + reduction
        if total_paye > reste_a_payer:
            messages.error(
                request, 
                f"Le montant total payé ({total_paye} USD) dépasse le reste à payer ({reste_a_payer} USD). "
                f"Montant versé: {montant_verse} USD, Réduction: {reduction} USD"
            )
            return redirect('payer_cpn', cpn_id=cpn_id)
        
        # Vérifier que le montant versé n'est pas négatif
        if montant_verse < 0:
            messages.error(request, "Le montant versé ne peut pas être négatif.")
            return redirect('payer_cpn', cpn_id=cpn_id)
        
        # Vérifier que la réduction n'est pas négative
        if reduction < 0:
            messages.error(request, "La réduction ne peut pas être négative.")
            return redirect('payer_cpn', cpn_id=cpn_id)
        
        # ==================== CRÉER LE PAIEMENT ====================
        Paiement.objects.create(
            patient=cpn.patient,
            service='CONS_PRENATALE',
            consultation_prenatale=cpn,
            montant_verse=montant_verse,
            montant_reduction=reduction,
            devise='USD',
            caissier=request.user,
        )
        
        # Message personnalisé selon le paiement
        nouveau_reste = reste_a_payer - reduction - montant_verse
        if nouveau_reste <= 0:
            messages.success(request, f"CPN n°{cpn.numero_consultation} de {cpn.patient.noms} complètement payée !")
        else:
            messages.success(request, f"Paiement enregistré. Reste à payer: {nouveau_reste} USD")
        
        return redirect('liste_cpn_a_payer')
    
    # Gestion de la fonction / rôle de l'utilisateur connecté
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None
    
    context = {
        'cpn': cpn,
        'patient': cpn.patient,
        'prix_base': prix_base,
        'total_deja_paye': total_deja_paye,
        'reste_a_payer': reste_a_payer,
        'fonctionKey': fonctionKey,
    }
    return render(request, 'back-end/maternite/payer_cpn.html', context)


# =====================================================================================================
# LISTE DE PAIEMENT DE PRESTATION
# =====================================================================================================
@login_required
def liste_cpn_a_payer(request):
    """
    Liste toutes les consultations prénatales avec dette (reste à payer > 0).
    """
    # CPN avec dette (reste_a_payer > 0)
    cpn_a_payer = ConsultationPrenatale.objects.filter(
        est_payee=False
    ).select_related(
        'dossier_maternite__patient',
        'prestation'
    ).order_by('date_prevue')
    
    # Filtrer celles qui ont vraiment une dette
    cpn_with_debt = [cpn for cpn in cpn_a_payer if cpn.reste_a_payer > 0]
    
    # Gestion de la fonction / rôle
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None
    
    context = {
        'cpn_a_payer': cpn_with_debt,
        'fonctionKey': fonctionKey,
    }
    return render(request, 'back-end/maternite/liste_cpn_a_payer.html', context)
# ======================================================================================
#  imprimer cpn
# =======================================================================================
@login_required
def imprimer_facture_cpn(request, cpn_id):
    """
    Affiche la facture d'une consultation prénatale.
    """
    cpn = get_object_or_404(
        ConsultationPrenatale.objects.select_related(
            'prestation',
            'dossier_maternite__patient'
        ),
        pk=cpn_id
    )
    
    # Récupérer tous les paiements pour cette CPN
    paiements = cpn.paiements.all().order_by('-date_paiement')
    
    context = {
        'cpn': cpn,
        'patient': cpn.patient,
        'paiements': paiements,
        'total_paye': cpn.total_deja_paye,
        'reste': cpn.reste_a_payer,
    }
    return render(request, 'back-end/maternite/facture_cpn.html', context)
#
# ====================================================================================
# AJOUTE CONSULTATION
# ====================================================================================
@login_required
def ajouter_consultation(request, dossier_id):
    dossier = get_object_or_404(Maternite, id=dossier_id)
    
    if request.method == 'POST':
        form = ConsultationMaterniteForm(request.POST)
        if form.is_valid():
            consultation = form.save(commit=False)
            consultation.dossier_maternite = dossier
            consultation.effectue_par = request.user
            consultation.save()
            
            messages.success(request, f"Consultation enregistrée pour {dossier.patient.noms}.") 
            return redirect('liste_admissions_maternite')
    else:
        form = ConsultationMaterniteForm()

    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None

    return render(request, 'back-end/maternite/ajouter_consultation.html', {
        'form': form,
        'dossier': dossier , 
        'fonctionKey' : fonctionKey
    })


# 
# ===================================================================================================
#  PAIEMENT DE LA CARTE DE FIDELITE
# ===================================================================================================
@login_required
def vue_paiement_carte_fidelite(request, patient_id):
    patient = get_object_or_404(Patient, id=patient_id)
    
    # 0. Récupérer le taux de change
    config = ConfigurationHopital.objects.first()
    taux = config.taux_usd_en_cdf if config else Decimal('2800.00')

    # 1. Récupérer la prestation "Carte de Fidélité"
    # On cherche une prestation qui contient "Carte" dans le libellé et est administrative
    try:
        prestation_carte = Prestation.objects.get(categorie='ADM', libelle__icontains="Carte")
    except (Prestation.DoesNotExist, Prestation.MultipleObjectsReturned):
        prestation_carte = Prestation.objects.filter(categorie='ADM', libelle__icontains="Carte").first()
        
    if not prestation_carte:
        messages.error(request, "La prestation 'Carte de Fidélité' n'est pas configurée.")
        return redirect('enregistrement_patient')
    
    prix_carte_usd = Decimal(str(prestation_carte.prix))

    # 2. Calcul du cumul des paiements déjà effectués pour la Carte
    # On filtre sur le service 'CARTE' (Assurez-vous d'utiliser ce mot clé dans Paiement)
    paiements_existants = Paiement.objects.filter(patient=patient, service='CARTE')
    total_deja_paye_usd = Decimal('0.00')
    
    for p in paiements_existants:
        if p.devise == 'CDF':
            total_deja_paye_usd += p.montant_verse / taux
        else:
            total_deja_paye_usd += p.montant_verse

    reste_a_payer_usd = prix_carte_usd - total_deja_paye_usd

    if request.method == 'POST':
        montant_saisi = Decimal(request.POST.get('montant', 0))
        devise = request.POST.get('devise')

        montant_test_usd = montant_saisi
        if devise == 'CDF':
            montant_test_usd = montant_saisi / taux

        # Vérification si le montant dépasse le reste à payer
        if montant_test_usd > (reste_a_payer_usd + Decimal('0.01')):
            messages.error(request, f"Le montant dépasse le prix de la carte ({reste_a_payer_usd:.2f} USD restants).")
        elif montant_saisi > 0:
            # Enregistrement du paiement
            Paiement.objects.create(
                patient=patient,
                service='CARTE', # Important pour le filtrage du cumul
                montant_verse=montant_saisi,
                devise=devise,
                caissier=request.user
            )
            
            nouveau_total_usd = total_deja_paye_usd + montant_test_usd
            
            # Vérification si la carte est totalement réglée
            if nouveau_total_usd >= (prix_carte_usd - Decimal('0.01')):
                patient.a_carte_fidelite = True # Assurez-vous que ce champ existe dans Patient
                patient.save()
                messages.success(request, f"Paiement terminé. La carte de {patient.noms} est activée.")
            else:
                messages.success(request, f"Paiement de {montant_saisi} {devise} enregistré. Reste : {(prix_carte_usd - nouveau_total_usd):.2f} USD")
            
            return redirect('enregistrement_patient')

    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None

    context = {
        'patient': patient,
        'reste_a_payer': reste_a_payer_usd,
        'reste_a_payer_cdf': reste_a_payer_usd * taux,
        'taux': taux,
        'prix_carte': prix_carte_usd,
        'libelle_prestation': prestation_carte.libelle,
        'fonctionKey': fonctionKey
    }
    return render(request, 'back-end/patient/paiement_prestation.html', context)


# 
# ========================================================================================
# PAYER DOSSIER MATERNITE
# ========================================================================================
@login_required
def payer_dossier_maternite(request, dossier_id):
    dossier = get_object_or_404(Maternite, id=dossier_id)
    
    # Récupération des données pour le formulaire
    prestation_mat = Prestation.objects.filter(categorie='MAT').first()
    prix_referentiel = prestation_mat.prix if prestation_mat else Decimal('150.00')
    config = ConfigurationHopital.objects.first()
    taux = config.taux_usd_en_cdf if config else Decimal('2500.00')

    # Calcul de ce qui a déjà été payé pour ce dossier
    paiements_existants = dossier.paiements.all()
    total_deja_verse = paiements_existants.aggregate(Sum('montant_verse'))['montant_verse__sum'] or Decimal('0.00')
    total_deja_reduit = paiements_existants.aggregate(Sum('montant_reduction'))['montant_reduction__sum'] or Decimal('0.00')

    # On suppose que tout est en USD pour simplifier (à adapter si tu veux gérer CDF par paiement)
    total_deja_paye_usd = total_deja_verse + total_deja_reduit

    reste_theorique = max(Decimal('0.00'), Decimal(str(prix_referentiel)) - total_deja_paye_usd)

    if request.method == 'POST':
        montant_raw = request.POST.get('montant', '0')
        reduction_raw = request.POST.get('montant_reduction', '0')
        reste_raw = request.POST.get('reste_a_payer', '0')
        devise = request.POST.get('devise', 'USD')
        
        try:
            montant = Decimal(montant_raw)
            reduction = Decimal(reduction_raw)
            reste = Decimal(reste_raw)
            
            # Conversion du montant versé en USD pour comparaison
            montant_en_usd = montant if devise == 'USD' else (montant / taux)
            reduction_en_usd = reduction if devise == 'USD' else (reduction / taux)

            # Vérification : total (déjà payé + nouveau + réduction) ne doit pas dépasser le forfait
            total_apres_paiement = total_deja_paye_usd + montant_en_usd + reduction_en_usd

            if total_apres_paiement > prix_referentiel:
                messages.error(
                    request,
                    f"Erreur : Le total des paiements (déjà payé + nouveau + réduction) dépasse "
                    f"le forfait Maternité de {prix_referentiel} USD."
                )
                return redirect('payer_dossier_maternite', dossier_id=dossier.id)
            
            # Création du paiement
            Paiement.objects.create(
                patient=dossier.patient,
                dossier_maternite=dossier,
                service='MATERNITE',
                montant_verse=montant,
                montant_reduction=reduction,
                devise=devise,
                reste_a_payer=reste,
                caissier=request.user
            )
            
            messages.success(request, f"Paiement de {montant} {devise} enregistré avec succès.")
            return redirect('liste_admissions_maternite')
            
        except (InvalidOperation, ValueError, TypeError):
            messages.error(request, "Erreur : Format de montant invalide.")
            return redirect('payer_dossier_maternite', dossier_id=dossier.id)
    
    # Affichage de la page en GET
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None

    return render(request, 'back-end/maternite/payer.html', {
        'dossier': dossier, 
        'prix_max': prix_referentiel,
        'taux': taux,
        'reste_theorique': reste_theorique,
        'fonctionKey': fonctionKey
    })#  
# =================================================================================================
# ENREGISTREMENT DE L'ACTE DE DECES 
# =================================================================================================
@login_required
def enregistrer_deces(request):
    patients = Patient.objects.all().order_by('noms')

    if request.method == 'POST':
        try:
            # Récupération de l'identité
            patient_id = request.POST.get('patient_id')
            nom_externe = request.POST.get('nom_patient_externe')
            
            # Récupération des infos biographiques et adresse
            date_naissance = request.POST.get('date_naissance')
            lieu_naissance = request.POST.get('lieu_naissance')
            adresse_avenue = request.POST.get('adresse_avenue')
            adresse_numero = request.POST.get('adresse_numero')
            adresse_quartier = request.POST.get('adresse_quartier')
            adresse_commune = request.POST.get('adresse_commune')
            
            # Infos décès
            date_deces = request.POST.get('date_deces')
            cause = request.POST.get('cause_deces')
            
            # Certification
            etablissement = request.POST.get('etablissement', "Hôpital Paradis Center")
            certifie = request.POST.get('certifie_par')
            numero_cnom = request.POST.get('numero_cnom')
            notes = request.POST.get('notes', '')

            # Validation (vérifie au moins les champs essentiels)
            if not date_deces or not cause or not certifie:
                messages.error(request, "Veuillez remplir tous les champs obligatoires (Date décès, Cause, Médecin).")
                return redirect('enregistrer_deces')

            # Création de l'objet avec tous les nouveaux champs
            Deces.objects.create(
                patient_id=patient_id if patient_id else None,
                nom_patient_externe=nom_externe if not patient_id else None,
                date_naissance=date_naissance,
                lieu_naissance=lieu_naissance,
                adresse_avenue=adresse_avenue,
                adresse_numero=adresse_numero,
                adresse_quartier=adresse_quartier,
                adresse_commune=adresse_commune,
                date_deces=date_deces,
                cause_deces=cause,
                etablissement=etablissement,
                certifie_par=certifie,
                numero_cnom=numero_cnom,
                notes=notes
            )

            messages.success(request, "Certificat de décès enregistré avec succès.")
            return redirect('liste_deces')

        except Exception as e:
            messages.error(request, f"Erreur lors de l'enregistrement : {str(e)}")
            return redirect('enregistrer_deces')

    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None

    return render(request, 'back-end/deces/enregistre.html', {'patients': patients, 'fonctionKey': fonctionKey})

#
# =========================================================================
# LISTE DES DECES 
# ========================================================================
@login_required
def liste_deces(request):
    # On récupère tous les décès, triés par date (du plus récent au plus ancien)
    deces_list = Deces.objects.all().order_by('-date_deces')

    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None
    return render(request, 'back-end/deces/liste.html', {'deces_list': deces_list, 'fonctionKey': fonctionKey})

#
# ==============================================================================
# IMPRIMER DECES 
# =============================================================================
@login_required
def imprimer_deces(request, deces_id):
    deces = get_object_or_404(Deces, id=deces_id)
    return render(request, 'back-end/deces/imprimer.html', {'deces': deces})


#
# =============================================================================
# PAYER DECES ACTE
# =============================================================================
@login_required
def enregistrer_paiement_deces(request, deces_id):
    deces = get_object_or_404(Deces, id=deces_id)
    
    # 1. VÉRIFICATION DU DOUBLON : Est-ce qu'un paiement existe déjà pour ce décès ?
    if deces.paiements.exists():
        messages.warning(request, "Attention : Ce décès a déjà été réglé.")
        return redirect('liste_deces')

    config = ConfigurationHopital.objects.first()
    taux = config.taux_usd_en_cdf if config else Decimal('2500.00')
    
    prestation = Prestation.objects.filter(libelle__icontains="acte de deces").first()
    prix_usd = prestation.prix if prestation else Decimal('0.00')
    prix_cdf = (prix_usd * taux).quantize(Decimal('1'), rounding=ROUND_HALF_UP)

    if request.method == 'POST':
        devise = request.POST.get('devise')
        try:
            montant_verse = Decimal(request.POST.get('montant_verse', '0')).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        except:
            montant_verse = Decimal('0')
            
        prix_requis = (prix_usd if devise == 'USD' else prix_cdf).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        
        # 2. VÉRIFICATION DU MONTANT
        if abs(montant_verse - prix_requis) > Decimal('0.05'): 
            messages.error(request, f"Paiement refusé : Le montant doit être de {prix_requis:.2f} {devise}.")
            return render(request, 'back-end/deces/payer.html', {
                'deces': deces, 'prix_usd': prix_usd, 'prix_cdf': prix_cdf, 'taux': taux
            })

        # 3. CRÉATION DU PAIEMENT (Double sécurité au cas où deux clics simultanés arrivent)
        if not deces.paiements.exists():
            Paiement.objects.create(
                patient=deces.patient if deces.patient else None,
                deces=deces,
                service='DECES',
                montant_verse=montant_verse,
                devise=devise,
                caissier=request.user
            )
            messages.success(request, "Paiement enregistré avec succès.")
        else:
            messages.error(request, "Erreur : Un paiement a été enregistré simultanément.")
            
        return redirect('liste_deces')

    # Affichage normal
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None

    return render(request, 'back-end/deces/payer.html', {
        'deces': deces, 'prix_usd': prix_usd, 'prix_cdf': prix_cdf, 
        'taux': taux, 'fonctionKey': fonctionKey
    })



#
# =========================================================================================
# LISTE DES PATIENTS CARTE DE FIDELITE 
# =========================================================================================
@login_required
def liste_patients_avec_carte(request):
    # On filtre uniquement les patients dont a_carte_fidelite est True
    patients_fideles = Patient.objects.filter(a_carte_fidelite=True).order_by('-date_creation')

    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None
    
    context = {
        'patients': patients_fideles,
        'title': "Patients avec Carte de Fidélité" ,
        'fonctionKey' : fonctionKey
    }
    return render(request, 'back-end/patient/liste_patients_carte.html', context)

#
# ==========================================================================================
# MODIFIER TYPE DE PATIENT
# ==========================================================================================
@login_required
def modifier_type_patient(request, patient_id):
    patient = get_object_or_404(Patient, id=patient_id)
    
    # RÈGLE : Bloquer l'accès si le type est déjà 'FIDELE'
    if patient.type_patient == 'FIDELE':
        messages.error(request, "Le statut 'Patient Fidèle' est définitif et ne peut plus être modifié.")
        return redirect('liste_patients_avec_carte')
    
    if request.method == 'POST':
        nouveau_type = request.POST.get('type_patient')
        patient.type_patient = nouveau_type
        patient.save()
        messages.success(request, f"Statut mis à jour.")
        return redirect('liste_patients_avec_carte')

    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None
    
    return render(request, 'back-end/patient/modifier_type.html', {'patient': patient , 'fonctionKey': fonctionKey})

#
# ==================================================================================================
#   SOIN RAPIDE HORS FICHE
# ==================================================================================================
@login_required
def enregistrer_soin_rapide(request):
    if request.method == 'POST':
        # Données du form
        nom_patient = request.POST.get('nom_patient')
        ids_prestations = request.POST.getlist('prestation_ids')
        reduction = Decimal(request.POST.get('reduction', '0.00'))
        devise_paiement = request.POST.get('devise') # 'USD' ou 'CDF'
        
        # Récupération des prestations et calcul total
        prestations = Prestation.objects.filter(id__in=ids_prestations)
        total_brut = sum(p.prix for p in prestations)
        
        # Calcul du net à payer en USD
        net_usd = total_brut - reduction
        
        # Gestion de la devise de paiement
        if devise_paiement == 'CDF':
            taux = ConfigurationHopital.get_taux()
            montant_verse = net_usd * taux
        else:
            montant_verse = net_usd

        try:
            with transaction.atomic():
                # 1. Création paiement
                paiement = Paiement.objects.create(
                    service='SOIN',
                    montant_verse=montant_verse,
                    montant_reduction=reduction,
                    devise=devise_paiement,
                    caissier=request.user,
                    reste_a_payer=Decimal('0.00')
                )
                
                # 2. Création des soins
                for p in prestations:
                    SoinOccasionnel.objects.create(
                        paiement=paiement,
                        nom_patient=nom_patient,
                        prestation=p,
                        effectue_par=request.user
                    )
            
            messages.success(request, "Paiement enregistré !")
            
            

        except Exception as e:
            messages.error(request, f"Erreur : {e}")
            return redirect('soin_rapide')
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None

    return render(request, 'back-end/soins/soin_rapide.html', {
        'prestations': Prestation.objects.filter(categorie='SOIN'),
        'taux': ConfigurationHopital.get_taux() ,
        'fonctionKey' : fonctionKey,
    })


#
# =========================================================================================
# IMPRIMER FACTURE PATIENT OCCASIONNEL
# =========================================================================================
@login_required
def facture_print(request, paiement_id):
    # On récupère le paiement spécifique
    paiement = get_object_or_404(Paiement, id=paiement_id)
    
    # On récupère les soins liés à ce paiement via le related_name 'soins_lies'
    soins = paiement.soins_lies.all()
    
    # On affiche le template de la facture (que tu as déjà sûrement créé)
    return render(request, 'back-end/soins/facture_print.html', {
        'paiement': paiement,
        'soins': soins
    })

#
# =========================================================================================
# LISTE SOINS PATIENT OCCASIONNEL
# =========================================================================================
@login_required
def liste_soins_traitement(request):
    # On filtre les soins créés aujourd'hui
    aujourd_hui = timezone.now().date()
    soins = SoinOccasionnel.objects.filter(date_soin__date=aujourd_hui).order_by('-date_soin')
    

    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None

    return render(request, 'back-end/soins/liste_soins_traitement.html', {
        'soins': soins , 
        'fonctionKey' : fonctionKey
    })

#
# ============================================================================================
# MARQUE TRAITEMENT FAIT 
# ============================================================================================
@login_required
def marquer_fait(request, soin_id):
    soin = get_object_or_404(SoinOccasionnel, id=soin_id)
    soin.est_effectue = True
    soin.save()
    return redirect('liste_soins_traitement')

#
# ============================================================================================
# HISTORIQUE DES SOINS RAPIDE  
# =============================================================================================
@login_required
def historique_soins(request):
    # On récupère tous les paiements qui ont au moins un soin lié
    # .distinct() évite les doublons si une requête SQL renvoie plusieurs fois le même paiement
    paiements = Paiement.objects.filter(soins_lies__isnull=False).distinct().order_by('-date_paiement')

    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None
    
    return render(request, 'back-end/soins/historique_soins.html', {
        'paiements': paiements, 
        'fonctionKey': fonctionKey
    })


#
# ==============================================================================================
# ENREGISTREMENT DES PRODUITS PHARMACEUTIQUES
# ==============================================================================================
@login_required
def ajouter_produit(request):
    """Vue pour enregistrer une nouvelle référence de médicament en stock"""
    if request.method == 'POST':
        form = ProduitPharmacieForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Le produit a été enregistré avec succès.")
            # Redirige vers la liste des produits ou la gestion de stock
            return redirect('gestion_pharmacie') 
        else:
            messages.error(request, "Erreur lors de l'enregistrement. Vérifie les données.")
    else:
        form = ProduitPharmacieForm()

    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None
    
    return render(request, 'back-end/pharmacie/ajouter_produit.html', {'form': form ,'fonctionKey':fonctionKey})


# 
# ====================================================================================
# LISTE DES MEDICAMENTS 
# ====================================================================================
@login_required
def gestion_pharmacie(request):
    # 1. Annotation : Calcul des entrées et des sorties séparément
    # On utilise 'les_lots__quantite_initiale' et 'les_lots__sorties__quantite_vendue'
    # pour traverser les relations correctement.
    produits = ProduitPharmacie.objects.annotate(
        total_entrees=Sum('les_lots__quantite_initiale'),
        total_sorties=Sum('les_lots__sorties__quantite_vendue')
    ).annotate(
        # 2. Calcul du stock réel : (Entrées - Sorties)
        # Coalesce transforme les valeurs NULL en 0
        stock_reel=ExpressionWrapper(
            Coalesce('total_entrees', 0) - Coalesce('total_sorties', 0),
            output_field=IntegerField()
        )
    ).order_by('nom')
    
    # Calcul de la valeur totale pour chaque produit avant de passer au template
    for p in produits:
        p.valeur_totale = p.stock_reel * p.prix_vente_unitaire
    
    # Gestion des rôles
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None
    
    # Récupération du taux de change
    taux_change = ConfigurationHopital.get_taux()

    context = {
        'produits': produits, 
        'fonctionKey': fonctionKey,
        'taux': taux_change
    }
    
    return render(request, 'back-end/pharmacie/gestion_stock.html', context)

#
# ====================================================================================
# GESTION DES STOCKS
# ====================================================================================
@login_required
def ajouter_lot(request):
    if request.method == 'POST':
        form = LotPharmacieForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Lot ajouté avec succès, stock mis à jour.")
            return redirect('gestion_pharmacie')
    else:
        form = LotPharmacieForm()
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None

    return render(request, 'back-end/pharmacie/ajouter_lot.html', {'form': form , 'fonctionKey':fonctionKey}) 

#
# =====================================================================================
# VENTE DE PRODUIT 
# =====================================================================================
@login_required
def enregistrer_vente(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            panier = data.get('panier_data', [])
            devise = data.get('devise', 'USD')
            montant_verse = Decimal(str(data.get('montant_verse', 0)))
            
            if not panier:
                return JsonResponse({'status': 'error', 'message': 'Le panier est vide.'})
            if montant_verse < 0:
                return JsonResponse({'status': 'error', 'message': 'Montant versé invalide.'})

            taux = Decimal(str(ConfigurationHopital.get_taux()))

            # Utilisation de la transaction pour garantir la cohérence
            with transaction.atomic():
                montant_total = Decimal('0.00')
                items_a_vendre = [] 
                
                # 1. Validation du stock et calcul du total
                for item in panier:
                    # select_for_update() verrouille le lot pour éviter les ventes simultanées
                    lot = LotPharmacie.objects.select_for_update().filter(
                        produit_id=item['id'], 
                        quantite_actuelle__gte=int(item['qte'])
                    ).first()
                    
                    if not lot:
                        produit = ProduitPharmacie.objects.get(id=item['id'])
                        return JsonResponse({'status': 'error', 'message': f'Stock insuffisant pour {produit.nom}'})

                    prix_u = Decimal(str(lot.produit.prix_vente_unitaire))
                    if devise == 'CDF':
                        prix_u *= taux
                    
                    montant_total += (prix_u * int(item['qte']))
                    items_a_vendre.append({'lot': lot, 'qte': int(item['qte'])})

                # 2. Validation financière
                if montant_verse > montant_total:
                    return JsonResponse({'status': 'error', 'message': 'Le montant versé dépasse le total.'})

                # 3. Création du paiement
                reste_a_payer = montant_total - montant_verse
                paiement = Paiement.objects.create(
                    montant_verse=montant_verse,
                    devise=devise,
                    service='PHARMACIE',
                    caissier=request.user,
                    reste_a_payer=reste_a_payer
                )

                # 4. Enregistrement des sorties
                # IMPORTANT : Le save() de SortiePharmacie décrémente le stock une seule fois.
                for item in items_a_vendre:
                    SortiePharmacie.objects.create(
                        paiement=paiement, 
                        lot=item['lot'], 
                        quantite_vendue=item['qte'],
                        vendu_par=request.user
                    )

            return JsonResponse({
                'status': 'success', 
                'message': 'Vente validée avec succès.',
                'dette': str(reste_a_payer)
            })

        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)})

    # GET : Liste des produits
    from django.db.models import Sum
    produits = ProduitPharmacie.objects.annotate(
        stock_reel=Sum('les_lots__quantite_actuelle')
    ).order_by('nom')
    
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None

    return render(request, 'back-end/pharmacie/enregistrer_vente.html', {
        'produits': produits,
        'taux_actuel': float(ConfigurationHopital.get_taux()),
        'fonctionKey': fonctionKey
    })


#
# =============================================================================================================================
# DASHBOARD COTE PHARMACIE 
# =============================================================================================================================
@login_required
def dashboard_ventes(request):
    # 1. Gestion du filtre de période
    periode = request.GET.get('periode', 'jour')
    periodes_map = {
        'jour': TruncDay('date_paiement'),
        'semaine': TruncWeek('date_paiement'),
        'mois': TruncMonth('date_paiement'),
    }
    trunc_func = periodes_map.get(periode, TruncDay('date_paiement'))

    # 2. Total Général ventilé par devise
    # Assure-toi que 'devise' est bien un champ dans ton modèle Paiement
    total_general = Paiement.objects.values('devise') \
        .annotate(grand_total=Sum('montant_verse'))

    # 3. Ventes par Utilisateur (Traçabilité)
    ventes_par_utilisateur = Paiement.objects.values('les_sorties__vendu_par__username', 'devise') \
        .annotate(total_vendu=Sum('montant_verse')) \
        .order_by('-total_vendu')

    # 4. Stats des ventes regroupées par période et devise
    stats_ventes = Paiement.objects.annotate(date_groupee=trunc_func) \
        .values('date_groupee', 'devise') \
        .annotate(total_periode=Sum('montant_verse')) \
        .order_by('-date_groupee', 'devise')

    # 5. Top 5 Produits par Bénéfice
    top_benefices = SortiePharmacie.objects.values('lot__produit__nom') \
        .annotate(
            benefice_total=Sum(
                (F('lot__produit__prix_vente_unitaire') - F('lot__produit__prix_achat_unitaire')) 
                * F('quantite_vendue'),
                output_field=DecimalField()
            )
        ).order_by('-benefice_total')[:5]

    # 6. Dettes en cours
    dettes_en_cours = Paiement.objects.filter(reste_a_payer__gt=0) \
        .prefetch_related('les_sorties__vendu_par')

    # 7. Stocks critiques
    produits_critiques = LotPharmacie.objects.filter(quantite_actuelle__lt=5) \
        .select_related('produit')

    # 8. KPIs du jour
    aujourdhui = timezone.now().date()
    nombre_ventes = Paiement.objects.filter(date_paiement__date=aujourdhui).count()

    # 9. Rôle
    role_obj = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role_obj.fonctionKey.roleName if (role_obj and role_obj.fonctionKey) else "Invité"

    context = {
        'stats_ventes': stats_ventes,
        'total_general': total_general,
        'ventes_par_utilisateur': ventes_par_utilisateur,
        'top_benefices': top_benefices,
        'dettes_en_cours': dettes_en_cours,
        'produits_critiques': produits_critiques,
        'nb_ventes': nombre_ventes,
        'periode_actuelle': periode,
        'fonctionKey': fonctionKey
    }
    return render(request, 'back-end/pharmacie/dashboard.html', context)

# 
# ==================================================================================================
# LISTE DES VENTES
# ==================================================================================================
@login_required
def liste_ventes(request):
    # Correction ici : le chemin correct est les_sorties -> lot -> produit
    ventes = Paiement.objects.filter(service='PHARMACIE') \
                             .prefetch_related('les_sorties__lot__produit') \
                             .order_by('-date_paiement')

    role_obj = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role_obj.fonctionKey.roleName if (role_obj and role_obj.fonctionKey) else "Invité"

    return render(request, 'back-end/pharmacie/liste_ventes.html', {
        'ventes': ventes,
        'fonctionKey': fonctionKey 
    })

#
# ===================================================================================================
# FACTURATION DES VENTES PRODUITS
# ===================================================================================================
@login_required
def details_facture(request, vente_id):
    facture = get_object_or_404(Paiement, id=vente_id)
    details = facture.les_sorties.select_related('lot__produit').all()
    
    for item in details:
        # Données du médicament
        produit = item.lot.produit
        item.nom_medicament = produit.nom
        item.forme_medicament = produit.forme
        item.dosage_medicament = produit.dosage
        
        # Calculs financiers
        item.prix_unitaire = produit.prix_vente_unitaire 
        item.total_ligne = item.prix_unitaire * item.quantite_vendue
        
    context = {
        'facture': facture,
        'details': details,
    }
    return render(request, 'back-end/pharmacie/facture_print.html', context)

#
# ===============================================================================================
# VALIDER VENTE PHARMACIE
# ===============================================================================================
@csrf_exempt
def valider_vente(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            panier = data.get('panier')
            devise = data.get('devise')

            # 1. Créer le paiement
            paiement = Paiement.objects.create(devise=devise)

            # 2. Enregistrer les sorties en utilisant le lot
            for item in panier:
                SortiePharmacie.objects.create(
                    paiement=paiement,
                    # ICI : utilise 'lot_id' au lieu de 'produit_id'
                    lot_id=item['lot_id'], 
                    quantite_vendue=item['quantite']
                )
            
            return JsonResponse({'success': True})
        
        except Exception as e:
            return JsonResponse({'success': False, 'message': str(e)})
            
    return JsonResponse({'success': False, 'message': 'Méthode non autorisée'})

#
# ===============================================================================================
# ORIENTATIONS
# ===============================================================================================
@login_required
def service_destinataire_view(request):
    # 1. GESTION DE LA VALIDATION (Marquer comme traité)
    if request.method == 'POST' and request.POST.get('orientation_id'):
        orientation = get_object_or_404(Orientation, id=request.POST.get('orientation_id'))
        orientation.est_admis = True
        orientation.save()
        return redirect('service_liste_attente')

    # 2. IDENTIFICATION DU RÔLE
    role_obj = Fonction.objects.filter(userKey=request.user).first()
    fonction_nom = role_obj.fonctionKey.roleName.strip().lower() if (role_obj and role_obj.fonctionKey) else ""

    # 3. LOGIQUE DE FILTRAGE DES SERVICES
    # Liste des services nécessitant une saisie de compte rendu
    services_avec_compte_rendu = ['bloc', 'accouchement']
    doit_saisir_compte_rendu = any(s in fonction_nom for s in services_avec_compte_rendu)

    # Définition des destinations autorisées par rôle
    if 'pharmacien' in fonction_nom:
        destinations_autorisees = ['PHARMACIE']
    elif 'infirmier' in fonction_nom or 'medecin' in fonction_nom:
        destinations_autorisees = ['SALLE_SOINS', 'BLOC_OPERATOIRE', 'ACCOUCHEMENT']
    elif 'hospitalisation' in fonction_nom:
        destinations_autorisees = ['HOSPITALISATION']
    else:
        destinations_autorisees = []

    # 4. RÉCUPÉRATION DES ORIENTATIONS
    orientations = Orientation.objects.filter(
        destination__in=destinations_autorisees,
        est_admis=False
    ).select_related(
        'consultation__triage__patient',
        'consultation__medecin'
    ).prefetch_related(
        'consultation__ordonnance_set__medicaments'
    )

    # 5. RENDU DU TEMPLATE
    return render(request, 'back-end/orientation/liste_attente.html', {
        'orientations': orientations, 
        'fonctionKey': role_obj.fonctionKey.roleName if role_obj else "Invité",
        'doit_saisir_compte_rendu': doit_saisir_compte_rendu
    })


#
# ================================================================================================
# HISTORIQUE DES DOSSIER ORIENTE ET TRAITE
# ===============================================================================================
@login_required
def service_historique_view(request):
    role_obj = Fonction.objects.filter(userKey=request.user).first()
    fonction_nom = role_obj.fonctionKey.roleName.strip().lower() if (role_obj and role_obj.fonctionKey) else ""
    fonctionKey = role_obj.fonctionKey.roleName if role_obj else "Invité"

    # 1. DÉFINITION DES DESTINATIONS AUTORISÉES SELON LE RÔLE
    if 'infirmier' in fonction_nom:
        # Ajout de 'ACCOUCHEMENT' ici
        destinations_autorisees = ['SALLE_SOINS', 'BLOC_OPERATOIRE', 'ACCOUCHEMENT']
    elif 'pharmacien' in fonction_nom:
        destinations_autorisees = ['PHARMACIE']
    elif 'hospitalisation' in fonction_nom:
        destinations_autorisees = ['HOSPITALISATION']
    else:
        destinations_autorisees = ['BLOC_OPERATOIRE'] if 'bloc' in fonction_nom else []

    # 2. RÉCUPÉRATION DES ADMIS (HISTORIQUE)
    orientations = Orientation.objects.filter(
        destination__in=destinations_autorisees,
        est_admis=True
    ).order_by('-date_orientation')

    return render(request, 'back-end/orientation/historique.html', {
        'orientations': orientations,
        'fonctionKey': fonctionKey
    })


# 
# ===================================================================================================
# BLOC OPERATOIRE
# ===================================================================================================
@login_required
def gerer_bloc_operatoire(request, consultation_id):
    consultation = get_object_or_404(Consultation, id=consultation_id)
    
    # 1. Récupération ou création
    bloc, created = BlocOperatoire.objects.get_or_create(
        consultation=consultation,
        defaults={
            'constantes_pre_op': f"TA: {consultation.triage.tension_arterielle} | Pouls: {consultation.triage.frequence_cardiaque} | Temp: {consultation.triage.temperature}"
        }
    )
    
    # 2. Récupération des prestations de type Chirurgie pour le menu
    prestations_chir = Prestation.objects.filter(categorie='CHIR')

    if request.method == 'POST':
        # Mise à jour des informations
        bloc.acte_realise = request.POST.get('acte_realise')
        bloc.statut = request.POST.get('statut', 'TERMINE')
        bloc.chirurgien = request.user
        
        # Sauvegarde de la prestation choisie
        prestation_id = request.POST.get('prestation_id')
        if prestation_id:
            bloc.prestation_id = prestation_id
            
        if bloc.statut == 'TERMINE':
            bloc.date_fin = timezone.now()
        
        bloc.save()
        
        # Suggestion : Facturation automatique ici si nécessaire
        messages.success(request, "Informations de bloc mises à jour avec succès.")
        return redirect('service_liste_attente')

    role_obj = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role_obj.fonctionKey.roleName if (role_obj and role_obj.fonctionKey) else "Invité"

    context = {
        'consultation': consultation,
        'bloc': bloc,
        'patient': consultation.triage.patient,
        'fonctionKey': fonctionKey,
        'prestations_chir': prestations_chir, # Ajouté pour le template
    }
    return render(request, 'back-end/bloc/saisir_compte_rendu.html', context)


#
# ==================================================================================================
# HISTORIQUE DU BLOC OPERATOIRE
# ==================================================================================================
@login_required
def historique_bloc_operatoire(request):
    # 1. Récupération de l'historique de base
    # On exclut les annulés et on optimise les accès aux relations (select_related)
    historique = BlocOperatoire.objects.exclude(statut='ANNULE').select_related(
        'consultation__triage__patient', 
        'chirurgien', 
        'prestation'
    ).order_by('-date_programmee')

    # 2. Recherche par nom de patient
    query = request.GET.get('q')
    if query:
        historique = historique.filter(consultation__triage__patient__noms__icontains=query)

    # 3. Calcul dynamique du reste à payer pour chaque opération
    # C'est ici que l'on vérifie combien a été payé pour chaque bloc individuellement
    for op in historique:
        prix_total = op.prestation.prix if op.prestation else Decimal('0.00')
        
        # Somme des paiements et des réductions pour ce bloc précis
        paiements_du_bloc = Paiement.objects.filter(bloc_op=op)
        total_verse = paiements_du_bloc.aggregate(total=Sum('montant_verse'))['total'] or Decimal('0.00')
        total_reductions = paiements_du_bloc.aggregate(total=Sum('montant_reduction'))['total'] or Decimal('0.00')
        
        # On injecte l'attribut calculé directement dans l'objet pour l'utiliser dans le template
        op.reste_a_payer = max(Decimal('0.00'), prix_total - (total_verse + total_reductions))

    # 4. Gestion des rôles utilisateur
    role_obj = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role_obj.fonctionKey.roleName if (role_obj and role_obj.fonctionKey) else "Invité"

    # 5. Préparation du contexte
    context = {
        'historique': historique,
        'query': query,
        'fonctionKey': fonctionKey
    }
    
    return render(request, 'back-end/bloc/historique_operations.html', context)



#
# ===========================================================================================================
# CAISSE POUR PAYER L'OPERATION
# ===========================================================================================================
@login_required
def encaisser_bloc(request, bloc_id):
    # 1. Vérification de l'existence de l'objet
    bloc = get_object_or_404(BlocOperatoire, id=bloc_id)
    consultation = bloc.consultation
    
    # 2. Récupération de la configuration (Taux)
    config = ConfigurationHopital.objects.first()
    taux = config.taux_usd_en_cdf if config and config.taux_usd_en_cdf else Decimal('2500')
    
    # 3. Calcul du reste à payer (Calcul basé sur l'historique des paiements de ce bloc)
    prix_chirurgie = bloc.prestation.prix if bloc.prestation else Decimal('0.00')
    paiements_bloc = Paiement.objects.filter(bloc_op=bloc)
    
    total_verse = paiements_bloc.aggregate(total=Sum('montant_verse'))['total'] or Decimal('0.00')
    total_reductions = paiements_bloc.aggregate(total=Sum('montant_reduction'))['total'] or Decimal('0.00')
    
    reste_a_payer = max(Decimal('0.00'), prix_chirurgie - (total_verse + total_reductions))

    # 4. Traitement du formulaire
    if request.method == 'POST':
        # Vérification si le bloc est déjà totalement payé (sécurité supplémentaire)
        if reste_a_payer <= 0:
            messages.warning(request, "Ce bloc est déjà soldé.")
            return redirect('historique_paiements', patient_id=consultation.triage.patient.id)

        devise = request.POST.get('devise', 'USD')
        try:
            montant_recu = Decimal(request.POST.get('montant_verse', 0))
            reduction_usd = Decimal(request.POST.get('montant_reduction', 0))
        except:
            messages.error(request, "Format de montant invalide.")
            return redirect('encaisser_bloc', bloc_id=bloc.id)
        
        # Conversion du montant versé en USD
        montant_verse_usd = montant_recu / taux if devise == 'CDF' else montant_recu
        total_a_deduire = montant_verse_usd + reduction_usd
        
        # VÉRIFICATION : Le paiement ne doit pas dépasser le reste à payer
        if total_a_deduire > (reste_a_payer + Decimal('0.01')):
            messages.error(request, f"Erreur : Le montant total ({total_a_deduire:.2f} USD) dépasse le reste à payer ({reste_a_payer:.2f} USD).")
            return redirect('encaisser_bloc', bloc_id=bloc.id)
        
        # Création du paiement
        nouveau_reste = reste_a_payer - total_a_deduire
        
        Paiement.objects.create(
            patient=consultation.triage.patient,
            consultation=consultation,
            bloc_op=bloc,
            service='CHIRURGIE',
            montant_verse=montant_verse_usd,
            montant_reduction=reduction_usd,
            reste_a_payer=max(Decimal('0.00'), nouveau_reste),
            devise=devise,
            caissier=request.user,
            date_paiement=timezone.now()
        )

        messages.success(request, "Paiement du bloc opératoire enregistré avec succès.")
        return redirect('historique_paiements', patient_id=consultation.triage.patient.id)

    # 5. Gestion des rôles (pour le template)
    role_obj = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role_obj.fonctionKey.roleName if (role_obj and role_obj.fonctionKey) else "Invité"

    context = {
        'bloc': bloc,
        'prix_chirurgie': prix_chirurgie,
        'reste_a_payer': reste_a_payer,
        'taux': taux,
        'fonctionKey': fonctionKey
    }
    return render(request, 'back-end/caisse/encaisser_bloc.html', context) 

#
# ====================================================================================================
# REDIGER RAPPORT PAR LE MEDECIN
# =====================================================================================================
@login_required
def rediger_compte_rendu(request, bloc_id):
    bloc = get_object_or_404(BlocOperatoire, id=bloc_id)
    
    if request.method == 'POST':
        # Enregistrement du rapport et finalisation
        bloc.acte_realise = request.POST.get('acte_realise')
        bloc.statut = 'TERMINE' # On passe l'opération à terminé
        bloc.date_fin = timezone.now() # On horodate la fin
        bloc.save()
        return redirect('service_historique') 
        
    role_obj = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role_obj.fonctionKey.roleName if (role_obj and role_obj.fonctionKey) else "Invité"

    return render(request, 'back-end/bloc/rediger_rapport.html', {
        'bloc': bloc, 
        'fonctionKey': fonctionKey
    })

#
# ===================================================================================================
# VOIR LE RAPPORT REDIGER
# ====================================================================================================
@login_required
def voir_rapport(request, bloc_id):
    # Récupère l'objet bloc
    bloc = get_object_or_404(BlocOperatoire, id=bloc_id)
    
    role_obj = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role_obj.fonctionKey.roleName if (role_obj and role_obj.fonctionKey) else "Invité"

    return render(request, 'back-end/bloc/voir_rapport.html', {
        'bloc': bloc ,
        'fonctionKey' : fonctionKey
    })

#
# =======================================================================================
# PRESTATION ACCOUCHEMENT  (saisir fiche accouchement apres acouchement)
# =======================================================================================
@login_required
def saisir_fiche_accouchement_view(request, consultation_id):
    consultation = get_object_or_404(Consultation, id=consultation_id)
    prestations = Prestation.objects.filter(categorie='MAT')

    if request.method == 'POST':
        # Récupération de tous les champs
        prestation_id = request.POST.get('prestation_id')
        type_acc = request.POST.get('type_accouchement')
        sexe_bebe = request.POST.get('sexe_bebe')
        poids_bebe = request.POST.get('poids_bebe')
        score_apgar = request.POST.get('score_apgar')
        heure_naissance = request.POST.get('heure_naissance')
        age_gestationnel = request.POST.get('age_gestationnel')
        groupe_sanguin = request.POST.get('groupe_sanguin')
        crier = request.POST.get('crier')
        mode_accouchement = request.POST.get('mode_accouchement')
        
        # ATCD Mère
        pgad = request.POST.get('pgad')
        cpn = request.POST.get('cpn')
        iug = request.POST.get('iug')
        rpm = request.POST.get('rpm')
        fievre = request.POST.get('fievre')
        aspect_la = request.POST.get('aspect_la')
        pathologie_morbide = request.POST.get('pathologie_morbide')
        medicament_recu = request.POST.get('medicament_recu')
        
        # Transfert
        mode_transfert = request.POST.get('mode_transfert')
        habillement = request.POST.get('habillement')
        ca = request.POST.get('ca')
        selle = request.POST.get('selle')
        
        # Examen physique
        crane = request.POST.get('crane')
        conjonctive = request.POST.get('conjonctive')
        poumons = request.POST.get('poumons')
        saturation = request.POST.get('saturation')
        indice_silverman = request.POST.get('indice_silverman')
        membre = request.POST.get('membre')
        organes_genitaux = request.POST.get('organes_genitaux')
        autres_organes = request.POST.get('autres_organes')
        autres_informations = request.POST.get('autres_informations')
        
        # Neurologique - Comportement
        vigilance = request.POST.get('vigilance')
        cri = request.POST.get('cri')
        motilite_spontanee = request.POST.get('motilite_spontanee')
        motilite_provoquee = request.POST.get('motilite_provoquee')
        
        # Tonus - Passive
        attitude_repos = request.POST.get('attitude_repos')
        manoeuvre_echarpe = request.POST.get('manoeuvre_echarpe')
        retour_flexion_avantbras = request.POST.get('retour_flexion_avantbras')
        angle_poplite = request.POST.get('angle_poplite')
        talon_oreille = request.POST.get('talon_oreille')
        
        # Tonus - Active
        redressement_tete = request.POST.get('redressement_tete')
        redressement_globale = request.POST.get('redressement_globale')
        manœuvre_tire_assis = request.POST.get('manœuvre_tire_assis')
        
        # Réflexes
        succion_deglutition = request.POST.get('succion_deglutition')
        tendance_mordre = request.POST.get('tendance_mordre')
        grasping = request.POST.get('grasping')
        moro = request.POST.get('moro')
        extension_croisee = request.POST.get('extension_croisee')
        galant = request.POST.get('galant')
        incurvation = request.POST.get('incurvation')
        
        # Appréciation
        age_clinique = request.POST.get('age_clinique')
        finnstrom = request.POST.get('finnstrom')
        thompson = request.POST.get('thompson')
        appreciation_terme = request.POST.get('appreciation_terme')
        appreciation_poids = request.POST.get('appreciation_poids')
        
        # Diagnostic
        diagnostic = request.POST.get('diagnostic')
        programme = request.POST.get('programme')
        conduite_a_tenir = request.POST.get('conduite_a_tenir')
        examens_demandes = request.POST.get('examens_demandes')
        
        notes = request.POST.get('notes')

        # Vérification des champs obligatoires
        if not prestation_id or not type_acc or not sexe_bebe or not poids_bebe:
            messages.error(request, "Veuillez remplir tous les champs obligatoires.")
            return redirect('saisir_fiche_accouchement', consultation_id=consultation.id)

        try:
            prestation = Prestation.objects.get(id=prestation_id)

            FicheAccouchement.objects.create(
                consultation=consultation,
                prestation=prestation,
                type_accouchement=type_acc,
                sexe_bebe=sexe_bebe,
                poids_bebe=poids_bebe,
                score_apgar=score_apgar,
                heure_naissance=heure_naissance,
                age_gestationnel=age_gestationnel,
                groupe_sanguin=groupe_sanguin,
                crier=crier,
                mode_accouchement=mode_accouchement,
                pgad=pgad,
                cpn=cpn,
                iug=iug,
                rpm=rpm,
                fievre=fievre,
                aspect_la=aspect_la,
                pathologie_morbide=pathologie_morbide,
                medicament_recu=medicament_recu,
                mode_transfert=mode_transfert,
                habillement=habillement,
                ca=ca,
                selle=selle,
                crane=crane,
                conjonctive=conjonctive,
                poumons=poumons,
                saturation=saturation,
                indice_silverman=indice_silverman,
                membre=membre,
                organes_genitaux=organes_genitaux,
                autres_organes=autres_organes,
                autres_informations=autres_informations,
                vigilance=vigilance,
                cri=cri,
                motilite_spontanee=motilite_spontanee,
                motilite_provoquee=motilite_provoquee,
                attitude_repos=attitude_repos,
                manoeuvre_echarpe=manoeuvre_echarpe,
                retour_flexion_avantbras=retour_flexion_avantbras,
                angle_poplite=angle_poplite,
                talon_oreille=talon_oreille,
                redressement_tete=redressement_tete,
                redressement_globale=redressement_globale,
                manœuvre_tire_assis=manœuvre_tire_assis,
                succion_deglutition=succion_deglutition,
                tendance_mordre=tendance_mordre,
                grasping=grasping,
                moro=moro,
                extension_croisee=extension_croisee,
                galant=galant,
                incurvation=incurvation,
                age_clinique=age_clinique,
                finnstrom=finnstrom,
                thompson=thompson,
                appreciation_terme=appreciation_terme,
                appreciation_poids=appreciation_poids,
                diagnostic=diagnostic,
                programme=programme,
                conduite_a_tenir=conduite_a_tenir,
                examens_demandes=examens_demandes,
                notes=notes,
                auteur=request.user
            )
            messages.success(request, "Fiche d'accouchement enregistrée avec succès.")
            return redirect('liste_fiches_accouchement')  # ✅ CORRIGÉ

        except Prestation.DoesNotExist:
            messages.error(request, "La prestation sélectionnée est invalide.")
        except Exception as e:
            messages.error(request, f"Erreur lors de l'enregistrement : {e}")

    role_obj = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role_obj.fonctionKey.roleName if (role_obj and role_obj.fonctionKey) else "Invité"

    return render(request, 'back-end/accouchement/saisir_fiche.html', {
        'consultation': consultation,
        'prestations': prestations,
        'fonctionKey': fonctionKey
    })
#
# ======================================================================================================
#
# ======================================================================================================
@login_required
def saisir_cr_accouchement_view(request, consultation_id):
    """
    Saisie du compte-rendu d'accouchement.
    Autorise un seul CR par consultation, mais plusieurs CR par patiente (grossesses différentes).
    """
    consultation = get_object_or_404(Consultation, id=consultation_id)
    patient = consultation.triage.patient
    prestations = Prestation.objects.filter(categorie='MAT')
    
    # Vérifier si un CR existe déjà pour CETTE consultation
    try:
        cr_existant = CompteRenduAccouchement.objects.get(consultation=consultation)
        messages.warning(request, "Un compte-rendu existe déjà pour CETTE grossesse.")
        return redirect('liste_cr_accouchement')
    except CompteRenduAccouchement.DoesNotExist:
        pass  # Pas de CR, on peut créer
    
    # Optionnel : Vérifier les accouchements précédents
    anciens_cr = CompteRenduAccouchement.objects.filter(
        consultation__triage__patient=patient
    ).count()
    
    if anciens_cr > 0:
        messages.info(request, f"Cette patiente a déjà {anciens_cr} accouchement(s) enregistré(s).")
    
    if request.method == 'POST':
        prestation_id = request.POST.get('prestation_id')
        type_acc = request.POST.get('type_accouchement')
        details = request.POST.get('details_acte')
        
        # Validation des champs
        if not prestation_id:
            messages.error(request, "Veuillez sélectionner un forfait de maternité.")
            return redirect('saisir_cr_accouchement', consultation_id=consultation.id)
        
        if not type_acc:
            messages.error(request, "Veuillez sélectionner le type d'accouchement.")
            return redirect('saisir_cr_accouchement', consultation_id=consultation.id)
        
        if not details:
            messages.error(request, "Veuillez remplir les détails de l'intervention.")
            return redirect('saisir_cr_accouchement', consultation_id=consultation.id)

        try:
            with transaction.atomic():
                # Création du compte-rendu
                cr = CompteRenduAccouchement.objects.create(
                    consultation=consultation,
                    prestation=Prestation.objects.get(id=prestation_id),
                    type_accouchement=type_acc,
                    details_acte=details,
                    auteur=request.user
                )
                
                # Marquer l'orientation comme traitée (si existe)
                try:
                    orientation = consultation.orientation
                    if orientation:
                        orientation.est_admis = True
                        orientation.save()
                except:
                    pass
            
            messages.success(request, "Compte-rendu d'accouchement enregistré avec succès.")
            return redirect('liste_cr_accouchement')
            
        except Prestation.DoesNotExist:
            messages.error(request, "La prestation sélectionnée n'existe pas.")
            return redirect('saisir_cr_accouchement', consultation_id=consultation.id)
        except Exception as e:
            messages.error(request, f"Erreur critique : {str(e)}")
            return redirect('saisir_cr_accouchement', consultation_id=consultation.id)
    
    role_obj = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role_obj.fonctionKey.roleName if (role_obj and role_obj.fonctionKey) else "Invité"

    context = {
        'consultation': consultation,
        'prestations': prestations,
        'fonctionKey': fonctionKey,
        'anciens_cr_count': anciens_cr,
    }
    return render(request, 'back-end/accouchement/saisir_cr.html', context)
#
# ============================================================
# LISTE DES FICHES D'ACCOUCHEMENT
# ============================================================
@login_required
def liste_fiches_accouchement_view(request):
    query = request.GET.get('q', '')
    
    fiches = FicheAccouchement.objects.select_related(
        'consultation__triage__patient',
        'prestation',
        'auteur'
    ).order_by('-date_creation')

    if query:
        fiches = fiches.filter(
            Q(consultation__triage__patient__noms__icontains=query) |
            Q(diagnostic__icontains=query) |
            Q(notes__icontains=query)
        )

    paginator = Paginator(fiches, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    role_obj = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role_obj.fonctionKey.roleName if (role_obj and role_obj.fonctionKey) else "Invité"

    return render(request, 'back-end/accouchement/liste_fiches.html', {
        'page_obj': page_obj,
        'query': query,
        'fonctionKey': fonctionKey
    })

#
# =====================================================================================================
# DETAIL DE LA FICHE D'ACCOUCHEMENT
# ===================================================================================================== 
@login_required
def detail_fiche_accouchement_view(request, fiche_id):
    fiche = get_object_or_404(
        FicheAccouchement.objects.select_related(
            'consultation__triage__patient',
            'prestation',
            'auteur'
        ),
        pk=fiche_id
    )
    
    role_obj = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role_obj.fonctionKey.roleName if (role_obj and role_obj.fonctionKey) else "Invité"
    
    return render(request, 'back-end/accouchement/detail_fiche.html', {
        'fiche': fiche,
        'fonctionKey': fonctionKey
    })

# ====================================================================================================
# IMPRIMER FICHE ACCOUCHEMENT 
# ====================================================================================================
@login_required
def imprimer_fiche_accouchement(request, fiche_id):
    fiche = get_object_or_404(
        FicheAccouchement.objects.select_related(
            'consultation__triage__patient',
            'prestation',
            'auteur'
        ),
        pk=fiche_id
    )
    
    return render(request, 'back-end/accouchement/imprimer_fiche.html', {
        'fiche': fiche
    })

#
# ======================================================================================================
# liste des accouchement 
# ======================================================================================================
@login_required
def liste_cr_accouchement_view(request):
    # Récupérer tous les CR avec les relations utiles
    liste_cr = CompteRenduAccouchement.objects.select_related(
        'consultation__triage__patient',
        'auteur',
        'prestation'
    ).order_by('-date_creation')

    role_obj = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role_obj.fonctionKey.roleName if (role_obj and role_obj.fonctionKey) else "Invité"

    return render(request, 'back-end/accouchement/liste_cr.html', {
        'liste_cr': liste_cr,
        'fonctionKey': fonctionKey
    })

# ====================================================================================================
# facture ou imprimer accouchement
# ====================================================================================================
@login_required
def imprimer_cr_accouchement(request, cr_id):
    cr = get_object_or_404(
        CompteRenduAccouchement.objects.select_related(
            'consultation__triage__patient',
            'prestation'
        ),
        pk=cr_id
    )
    return render(request, 'back-end/accouchement/imprimer_cr.html', {'cr': cr})

#
# ====================================================================================================
# PAYER ACCOUCHEMENT
# ====================================================================================================
@login_required
def payer_accouchement_view(request, cr_id):
    cr = get_object_or_404(CompteRenduAccouchement, id=cr_id)
    taux = ConfigurationHopital.get_taux()
    
    # 1. Calculer le reste à payer actuel pour ce compte-rendu
    # Prix total du forfait
    total_forfait = cr.prestation.prix
    # Somme des paiements déjà effectués
    paiements_precedents = Paiement.objects.filter(compte_rendu=cr)
    total_deja_paye = paiements_precedents.aggregate(Sum('montant_verse'))['montant_verse__sum'] or Decimal('0.00')
    
    # Reste à payer en USD
    reste_a_payer_usd = total_forfait - total_deja_paye

    if request.method == 'POST':
        montant_saisi = Decimal(request.POST.get('montant_verse', 0))
        montant_reduction = Decimal(request.POST.get('montant_reduction', 0))
        devise = request.POST.get('devise', 'USD')
        
        # 2. Conversion du montant saisi en USD pour comparaison
        montant_en_usd = montant_saisi
        if devise == 'CDF':
            montant_en_usd = montant_saisi / taux
            
        # 3. Vérification : le total (paiement + réduction) ne doit pas dépasser le reste
        if (montant_en_usd + montant_reduction) > reste_a_payer_usd:
            messages.error(request, f"Le montant saisi dépasse la dette restante ({reste_a_payer_usd:.2f} USD).")
        else:
            try:
                Paiement.objects.create(
                    patient=cr.consultation.triage.patient,
                    compte_rendu=cr,
                    service='MATERNITE',
                    montant_verse=montant_en_usd, # On enregistre en USD
                    montant_reduction=montant_reduction,
                    devise=devise,
                    caissier=request.user,
                    date_paiement=timezone.now(),
                    reste_a_payer=max(Decimal('0.00'), reste_a_payer_usd - (montant_en_usd + montant_reduction))
                )
                messages.success(request, "Paiement enregistré avec succès.")
                return redirect('liste_cr_accouchement')
            except Exception as e:
                messages.error(request, f"Erreur système : {e}")

    # Récupération du rôle pour le template
    role_obj = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role_obj.fonctionKey.roleName if (role_obj and role_obj.fonctionKey) else "Invité"

    return render(request, 'back-end/accouchement/payer_cr.html', {
        'cr': cr,
        'reste_a_payer': reste_a_payer_usd,
        'taux': taux,
        'fonctionKey': fonctionKey
    })

#
# ====================================================================================================
# VOIR LE COMPTE RENDU 
# ====================================================================================================
@login_required
def voir_cr_accouchement_view(request, consultation_id):
    # Récupère le compte-rendu associé à la consultation
    cr = get_object_or_404(CompteRenduAccouchement, consultation__id=consultation_id)
    
    # Récupération du rôle pour le template (si nécessaire)
    role_obj = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role_obj.fonctionKey.roleName if (role_obj and role_obj.fonctionKey) else "Invité"

    return render(request, 'back-end/accouchement/voir_cr.html', {
        'cr': cr,
        'fonctionKey': fonctionKey
    })

# 
# =====================================================================================================
# ENREGISTRE LES PATIENTS DES ENTREPRISES
# =====================================================================================================
@login_required
def enregistrer_patient_entreprise(request):
    if request.method == 'POST':
        # On utilise un formulaire lié au modèle Patient
        form = PatientForm(request.POST)
        if form.is_valid():
            # On crée l'instance sans la sauvegarder immédiatement en BDD
            patient = form.save(commit=False)
            # On force le type à CONVENTIONNE comme demandé
            patient.type_patient = 'CONVENTIONNE'
            patient.save()
            
            messages.success(request, f"Le patient {patient.noms} a été enregistré avec succès.")
            return redirect('enregistrement_patient') # Remplacez par votre URL
        else:
            messages.error(request, "Erreur lors de l'enregistrement. Vérifiez les champs.")
    else:
        form = PatientForm()

    role_obj = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role_obj.fonctionKey.roleName if (role_obj and role_obj.fonctionKey) else "Invité"

    return render(request, 'back-end/patient/creer_patient_entreprise.html', {
        'form': form,
        'titre': "Enregistrer un patient d'entreprise" ,
        'fonctionKey' : fonctionKey
    })


#
# =================================================================================================
# NOUVELLE CONSULTATION
# =================================================================================================
@login_required
def creer_session_soins(request, patient_id):
    patient = get_object_or_404(Patient, id=patient_id)

    # 1. Vérification du rôle utilisateur
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None

    if fonctionKey not in ['receptionniste', 'caissier', 'admin']:
        messages.error(request, "Accès refusé : droits insuffisants.")
        return redirect('liste_patients')

    # 2. Vérification : Fiche payée obligatoire uniquement pour NOUVEAU
    # Ancien, Fidèle, Conventionné → pas obligatoire
    if patient.statut_p == 'NOUVEAU' and not patient.fiche_payee:
        messages.error(request, "Le patient doit d'abord payer sa fiche d'ouverture.")
        return redirect('enregistrement_patient')

    # 3. Traitement du formulaire
    if request.method == 'POST':
        # --- PROTECTION ANTI-DOUBLON ---
        seuil = timezone.now() - timedelta(seconds=10)
        doublon = SessionSoins.objects.filter(patient=patient, date_creation__gte=seuil).exists()
        if doublon:
            messages.warning(request, "Une session a déjà été créée très récemment pour ce patient.")
            return redirect('liste_sessions')

        prestation_ids = request.POST.getlist('prestations')
        if not prestation_ids:
            messages.error(request, "Veuillez sélectionner au moins une prestation.")
            return redirect('creer_session_soins', patient_id=patient.id)

        # Vérification des droits sur les prestations (Sexe)
        autorisees_qs = Prestation.objects.filter(categorie='CONS')
        if patient.sexe == 'F':
            autorisees_qs = autorisees_qs | Prestation.objects.filter(categorie='CONS_MAT')

        autorisees_ids = autorisees_qs.values_list('id', flat=True)

        for p_id in prestation_ids:
            if int(p_id) not in autorisees_ids:
                messages.error(request, "Erreur : Une prestation sélectionnée est invalide.")
                return redirect('creer_session_soins', patient_id=patient.id)

        # Création sécurisée
        try:
            with transaction.atomic():
                session = SessionSoins.objects.create(patient=patient)
                prestations = Prestation.objects.filter(id__in=prestation_ids)

                lignes = [
                    LigneFacture(session=session, prestation=p, prix_facture=p.prix)
                    for p in prestations
                ]
                LigneFacture.objects.bulk_create(lignes)

                messages.success(request, "Session créée avec succès.")
                return redirect('paiement_session', session_id=session.id)
        except Exception as e:
            messages.error(request, f"Erreur critique lors de la création : {str(e)}")

    # 4. Chargement des prestations autorisées pour l'affichage
    if patient.sexe == 'M':
        prestations = Prestation.objects.filter(categorie='CONS')
    else:
        prestations = Prestation.objects.filter(categorie__in=['CONS', 'CONS_MAT'])

    return render(request, 'back-end/consultation/creer_session.html', {
        'patient': patient,
        'prestations': prestations,
        'fonctionKey': fonctionKey
    })
#
# ===================================================================================================================
# LISTE DES SESSIONS
# ===================================================================================================================
@login_required
def liste_sessions(request):
    from decimal import Decimal
    from django.db.models import Sum

    from .models import SessionSoins, Fonction, ConfigurationHopital

    taux = ConfigurationHopital.get_taux()

    sessions = SessionSoins.objects.prefetch_related('items__prestation', 'paiements').all().order_by('-date_creation')

    for session in sessions:
        paiements = session.paiements.all()

        total_a_payer = session.total_a_payer or Decimal('0.00')

        total_paye_usd = Decimal('0.00')
        total_red_usd = Decimal('0.00')

        for p in paiements:
            if p.devise == 'CDF':
                total_paye_usd += (p.montant_verse or Decimal('0.00')) / taux
            else:
                total_paye_usd += (p.montant_verse or Decimal('0.00'))

            total_red_usd += (p.montant_reduction or Decimal('0.00'))

        session.total_verse = total_paye_usd
        session.total_reductions = total_red_usd
        session.reste_a_payer = max(Decimal('0.00'), total_a_payer - total_paye_usd - total_red_usd)
        session.est_payee = (session.reste_a_payer <= 0)

    role_obj = Fonction.objects.filter(userKey=request.user).first()
    fonction_key = role_obj.fonctionKey.roleName if role_obj and role_obj.fonctionKey else "Utilisateur"

    return render(request, 'back-end/consultation/liste_sessions.html', {
        'sessions': sessions,
        'fonctionKey': fonction_key,
    })

#
# IMPRIMER SESSION 
# ====================================================================================================================
@login_required
def imprimer_session(request, session_id):
    """
    Impression d'une seule session (une ligne de la liste).
    """
    session = get_object_or_404(SessionSoins.objects.prefetch_related('items__prestation', 'paiements'), pk=session_id)
    taux = ConfigurationHopital.get_taux()

    # Calculs identiques à liste_sessions
    total_a_payer = session.total_a_payer or Decimal('0.00')

    total_paye_usd = Decimal('0.00')
    total_red_usd = Decimal('0.00')

    for p in session.paiements.all():
        if p.devise == 'CDF':
            total_paye_usd += (p.montant_verse or Decimal('0.00')) / taux
        else:
            total_paye_usd += (p.montant_verse or Decimal('0.00'))

        total_red_usd += (p.montant_reduction or Decimal('0.00'))

    reste_a_payer = max(Decimal('0.00'), total_a_payer - total_paye_usd - total_red_usd)
    est_payee = reste_a_payer <= 0

    context = {
        'session': session,
        'total_a_payer': total_a_payer,
        'total_verse': total_paye_usd,
        'total_reductions': total_red_usd,
        'reste_a_payer': reste_a_payer,
        'est_payee': est_payee,
        'dateimpression': timezone.now(),
    }

    return render(request, 'back-end/consultation/imprimer_session.html', context)
#
# ====================================================================================================================
# PAIEMENT DESE SESSION(CONSULTATION)
# ====================================================================================================================
@login_required
def payer_session(request, session_id):
    """
    Vue permettant d'encaisser un paiement pour une session de soins donnée.
    - Les prix sont en USD.
    - Le patient peut payer en CDF ou USD.
    - On vérifie en USD qu'on ne paie pas plus que le reste.
    - On enregistre montant_verse dans la devise réelle (CDF ou USD).
    """
    from decimal import Decimal
    import django.db.models as models
    from django.shortcuts import get_object_or_404, redirect, render
    from django.contrib import messages

    from .models import SessionSoins, Paiement, ConfigurationHopital, Fonction

    session = get_object_or_404(SessionSoins, pk=session_id)
    taux = ConfigurationHopital.get_taux()  # 1 USD = X CDF

    # Vérification si déjà soldé (basé sur le calcul en USD)
    total_deja_paye_usd = Decimal('0.00')
    for p in session.paiements.all():
        if p.devise == 'CDF':
            total_deja_paye_usd += (p.montant_verse or Decimal('0.00')) / taux
        else:
            total_deja_paye_usd += (p.montant_verse or Decimal('0.00'))

    total_reductions_usd = sum(
        p.montant_reduction or Decimal('0.00') for p in session.paiements.all()
    )

    reste_a_payer_usd = max(
        Decimal('0.00'),
        session.total_a_payer - total_deja_paye_usd - total_reductions_usd
    )

    if reste_a_payer_usd <= 0:
        messages.warning(request, "Cette session est déjà soldée.")
        return redirect('liste_sessions')

    if request.method == 'POST':
        try:
            montant_saisi = Decimal(request.POST.get('montant', 0))  # dans la devise choisie
            reduction_usd = Decimal(request.POST.get('reduction', 0))  # réduction en USD
            devise = request.POST.get('devise', 'USD')  # 'USD' ou 'CDF'

            # Conversion du montant saisi en USD pour vérification
            montant_saisi_usd = montant_saisi / taux if devise == 'CDF' else montant_saisi

            # Vérification : on ne peut pas payer plus que le reste (en USD)
            if montant_saisi_usd + reduction_usd > reste_a_payer_usd:
                messages.error(
                    request,
                    f"Erreur : le montant payé ({montant_saisi_usd + reduction_usd:.2f} USD) "
                    f"dépasse le reste à payer ({reste_a_payer_usd:.2f} USD)."
                )
                return redirect('payer_session', session_id=session.id)

            # Enregistrement : montant_verse dans la devise réelle, réduction en USD
            Paiement.objects.create(
                session=session,
                patient=session.patient,
                service='SOIN',
                montant_verse=montant_saisi,   # CDF ou USD, tel que saisi
                montant_reduction=reduction_usd,
                devise=devise,                 # 'CDF' ou 'USD'
                caissier=request.user
            )

            messages.success(request, "Paiement et remise enregistrés avec succès.")
            return redirect('liste_sessions')

        except Exception as e:
            messages.error(request, f"Erreur lors du paiement : {str(e)}")

    # GET : affichage du formulaire
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None

    return render(request, 'back-end/consultation/payer_session.html', {
        'session': session,
        'reste_a_payer': reste_a_payer_usd,
        'reste_a_payer_cdf': reste_a_payer_usd * taux,
        'taux': taux,
        'fonctionKey': fonctionKey,
    })

#
# ==============================================================================================
# DETAILS DE CONSULTATION 
# ==============================================================================================
@login_required
def detail_consultation(request, session_id):
    session = get_object_or_404(SessionSoins, id=session_id)
    # On récupère tous les signes vitaux du patient lié à cette session
    historique_signes = SigneVital.objects.filter(patient=session.patient).order_by('-date_prelevement')


    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None

    return render(request, 'back-end/consultation/details.html', {
        'session': session,
        'historique_signes': historique_signes ,
        'fonctionKey' : fonctionKey
    })

#
# ===========================================================================================
# LISTE DES SESSIONS POUR INFIRMIER 
# ===========================================================================================
@login_required
def liste_sessions_infirmier(request):
    # On filtre uniquement les sessions qui ont au moins un paiement
    # On précharge 'items__prestation' pour que le template puisse accéder aux noms
    sessions = SessionSoins.objects.annotate(
        a_un_paiement=Exists(Paiement.objects.filter(session=OuterRef('pk')))
    ).filter(a_un_paiement=True).prefetch_related('items__prestation').order_by('-date_creation')

    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None

    return render(request, 'back-end/consultation/liste_sessions_infirmier.html', {
        'sessions': sessions,
        'fonctionKey': fonctionKey    
    })

#
# ===========================================================================================
# SIGNE VITAUX RELIE PAR UNE NOUVEL CONSULTATION
# ===========================================================================================
@login_required
def saisir_signes_vitaux(request, session_id):
    session = get_object_or_404(SessionSoins, id=session_id) 
    
    if request.method == 'POST':
        form = SigneVitalForm(request.POST)
        if form.is_valid():
            signes = form.save(commit=False)
            signes.session = session
            signes.patient = session.patient
            signes.infirmier = request.user
            signes.save()
            return redirect('liste_sessions_infirmier')
    else:
        form = SigneVitalForm()
    
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None

    return render(request, 'back-end/consultation/saisie_signes.html', {
        'form': form, 'session': session ,
        'fonctionKey' : fonctionKey
    })



#
# ===============================================================================================
# PAIEMENT DES DETTES COTE VENTE MEDICAMENT 
# ===============================================================================================
@login_required
def ajouter_paiement_dette(request, paiement_id):
    role = Fonction.objects.select_related('fonctionKey').filter(userKey=request.user).first()
    hopital_user = role.hopital if role else None
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None

    paiement = get_object_or_404(Paiement, id=paiement_id, hopital=hopital_user)
    taux = Decimal(str(ConfigurationHopital.get_taux()))

    if request.method == 'POST':
        montant_saisi = Decimal(str(request.POST.get('montant') or '0'))
        devise_paiement = request.POST.get('devise_paiement')
        devise_dette = paiement.devise

        montant_converti = montant_saisi

        if devise_paiement != devise_dette:
            if devise_paiement == 'USD' and devise_dette == 'CDF':
                montant_converti = montant_saisi * taux
            elif devise_paiement == 'CDF' and devise_dette == 'USD':
                montant_converti = montant_saisi / taux

        montant_converti = montant_converti.quantize(Decimal('0.01'))

        if montant_converti > paiement.reste_a_payer:
            messages.error(
                request,
                f"Le montant saisi ({montant_saisi} {devise_paiement}) dépasse la dette restante ({paiement.reste_a_payer} {devise_dette})."
            )
            return redirect('liste_ventes')

        with transaction.atomic():
            paiement.reste_a_payer -= montant_converti
            paiement.montant_verse += montant_converti
            paiement.save()

        messages.success(request, "Dette mise à jour avec succès.")
        return redirect('liste_ventes')

    return render(request, 'back-end/pharmacie/ajouter_paiement_dette.html', {
        'paiement': paiement,
        'taux': taux,
        'fonctionKey': fonctionKey
    })

# 
# ===========================================================================================================
# ENREGISTREMENT DU PATIENT EXTERNE POUR LES EXAMENS 
# =========================================================================================================== 
@login_required
def enregistrer_client_externe(request):
    if request.method == 'POST':
        form = ClientExterneForm(request.POST)
        if form.is_valid():
            client = form.save()
            # On redirige vers la création de la demande en passant l'ID du client
            return redirect('creer_demande_examen', client_id=client.id)
    else:
        form = ClientExterneForm()
    
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None

    return render(request, 'back-end/client/enregistrer_client.html', {'form': form, 'fonctionKey' : fonctionKey})


# 
# ===========================================================================================================
# ENREGISTREMENT EXEMAN DU PATIENT EXTERNE 
# =========================================================================================================== 
@login_required
def creer_demande_examen(request, client_id):
    client = get_object_or_404(ClientExterne, id=client_id)
    
    # 1. Gestion des rôles (Préservation de ta logique originale)
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None
    
    if request.method == 'POST':
        # 2. Récupération des IDs via les checkboxes
        ids_prestations = request.POST.getlist('prestations')
        
        if ids_prestations:
            # Création de la demande
            demande = DemandeExamenExterne.objects.create(client=client)
            demande.prestations.set(ids_prestations)
            
            # Calcul automatique du total
            total = demande.prestations.aggregate(Sum('prix'))['prix__sum'] or 0
            demande.total_a_payer = total
            demande.save()
            
            return redirect('liste_demandes_externes')
    
    # 3. Récupération des données pour le template avec le contrôle des rôles
    return render(request, 'back-end/client/creer_demande.html', {
        'client': client,
        'fonctionKey': fonctionKey, # Réintégré
        'prestations_labo': Prestation.objects.filter(categorie='LABO'),
        'prestations_radio': Prestation.objects.filter(categorie='RADIO'),
        'prestations_echo': Prestation.objects.filter(categorie='ECHO'),
    })

#
# ==================================================================================
# LISTE DE DEMANDE EXAMEN
# ==================================================================================
@login_required
def liste_demandes_externes(request):
    # CORRECTION : Remplacement de 'date_creation' par 'date_demande'
    # pour correspondre à la structure de votre modèle.
    demandes = DemandeExamenExterne.objects.all().order_by('-date_demande')

    # 1. Gestion des rôles
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None
    
    context = {
        'demandes': demandes,
        'fonctionKey': fonctionKey
    }
    return render(request, 'back-end/client/liste_demandes.html', context)


#
# ========================================================================================
# LISTE DE DEMANDE EXTERNE
# ========================================================================================
@login_required
def liste_examens_technicien(request):
    role_obj = Fonction.objects.filter(userKey=request.user).first()
    if not role_obj or not role_obj.fonctionKey:
        return render(request, 'back-end/error.html', {'message': "Accès refusé."})

    # On récupère le nom de sa fonction (ex: "Laborantin", "Radiologue")
    role_name = role_obj.fonctionKey.roleName.upper()
    
    # On définit la catégorie à filtrer selon le rôle
    # Vérifie bien que ces codes correspondent à tes choix dans Prestation.CATEGORIES
    cat_cible = None
    if 'LABO' in role_name: cat_cible = 'LABO'
    elif 'RADIO' in role_name: cat_cible = 'RADIO'
    elif 'ECHO' in role_name: cat_cible = 'ECHO'

    # Récupération des demandes qui contiennent au moins une prestation de cette catégorie
    demandes = DemandeExamenExterne.objects.filter(
        prestations__categorie=cat_cible
    ).distinct().order_by('-date_demande')

    historique_technique = []

    for dem in demandes:
        # On ne garde que les examens de la catégorie du technicien
        examens_filtres = dem.prestations.filter(categorie=cat_cible)
        
        if examens_filtres.exists():
            historique_technique.append({
                'id': dem.id,
                'patient': dem.client.noms,
                'date': dem.date_demande,
                'examens': examens_filtres,
                'statut': dem.statut
            })

    return render(request, 'back-end/client/liste_examens_technicien.html', {
        'historique_technique': historique_technique,
        'fonctionKey': role_obj.fonctionKey.roleName,
        'cat_cible': cat_cible
    })


#
# =========================================================================================================
# RESULTAT EXAMEN 
# =========================================================================================================
@login_required
def saisir_rapport(request, demande_id, prestation_id):
    # 1. On récupère la demande globale et la prestation spécifique
    demande = get_object_or_404(DemandeExamenExterne, id=demande_id)
    prestation = get_object_or_404(Prestation, id=prestation_id)
    
    # 2. On récupère ou on crée l'objet résultat associé à ce couple (demande + prestation)
    # Cela évite les erreurs si le résultat n'a pas encore été initialisé
    resultat, created = ExamenExterneResultat.objects.get_or_create(
        demande=demande,
        prestation=prestation,
        defaults={'rapport': '', 'statut': 'EN_ATTENTE'}
    )
    
    # 3. Traitement du formulaire
    if request.method == 'POST':
        rapport_texte = request.POST.get('rapport')
        
        # Enregistrement des données
        resultat.rapport = rapport_texte
        resultat.statut = 'TERMINE'  # On valide l'examen
        resultat.save()
        
        # Optionnel : Vérification globale pour passer la demande en TERMINE si tous les examens sont faits
        # Si tu veux que la demande passe en "TERMINE" globalement quand tous les examens le sont :
        # if not demande.resultats_examens.filter(statut='EN_ATTENTE').exists():
        #     demande.statut = 'TERMINE'
        #     demande.save()
            
        return redirect('liste_examens_technicien')
        
    # 4. Affichage de la page

    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None

    return render(request, 'back-end/client/saisir_rapport.html', {
        'demande': demande,
        'prestation': prestation,
        'resultat': resultat ,
        'fonctionKey' : fonctionKey
    })

#
# ========================================================================================================
# HISTORIQUE DES RESULTATS EXTERNE 
# ========================================================================================================
@login_required
def historique_examen_externe_technicien(request):
    # 1. Vérification du rôle
    role_obj = Fonction.objects.filter(userKey=request.user).first()
    if not role_obj or not role_obj.fonctionKey:
        return render(request, 'back-end/error.html', {'message': "Accès refusé."})

    role_name = role_obj.fonctionKey.roleName.upper()
    
    # Déterminer si l'utilisateur est un médecin ou un technicien
    is_medecin = 'MEDECIN' in role_name or 'DOCTEUR' in role_name
    
    # Définir la catégorie cible pour le technicien
    cat_cible = None
    if 'LABO' in role_name: cat_cible = 'LABO'
    elif 'RADIO' in role_name: cat_cible = 'RADIO'
    elif 'ECHO' in role_name: cat_cible = 'ECHO'

    # 2. Récupération des demandes
    if is_medecin:
        demandes = DemandeExamenExterne.objects.all().order_by('-date_demande')
    elif cat_cible:
        demandes = DemandeExamenExterne.objects.filter(
            prestations__categorie=cat_cible
        ).distinct().order_by('-date_demande')
    else:
        # Si ce n'est ni médecin ni technicien reconnu
        return render(request, 'back-end/error.html', {'message': "Accès non autorisé pour ce profil."})

    historique_technique = []

    for dem in demandes:
        # On récupère tous les examens de la demande
        tous_les_examens = dem.prestations.all() 
        
        details_examens = []
        for p in tous_les_examens:
            # Recherche du résultat
            res = ExamenExterneResultat.objects.filter(demande=dem, prestation=p).first()
            
            details_examens.append({
                'prestation': p,
                'statut': res.statut if res else 'EN_ATTENTE',
                'id_resultat': res.id if res else None,
                'rapport': res.rapport if res else None,
                # Autorisation d'édition/visualisation : le médecin voit tout, le technicien seulement sa catégorie
                'est_ma_categorie': is_medecin or (p.categorie == cat_cible)
            })

        # Reconstruction de l'objet historique complet
        historique_technique.append({
            'id': dem.id,
            'client': dem.client, # Informations complètes du client (objet)
            'patient': dem.client.noms, # Gardé pour compatibilité
            'date': dem.date_demande,
            'details': details_examens,
            'medecin_demandeur': dem.medecin_demandeur if hasattr(dem, 'medecin_demandeur') else "Non spécifié",
            'type_urgence': getattr(dem, 'urgence', 'Standard') # Exemple d'info supplémentaire
        })

    return render(request, 'back-end/client/historique_examen_externe_technicien.html', {
        'historique_technique': historique_technique,
        'fonctionKey': role_obj.fonctionKey.roleName,
        'is_medecin': is_medecin,
        'cat_cible': cat_cible
    })

# 
# ==================================================================================
# PAIEMENT DES L'EXAMEN EXTERNE
# ==================================================================================
@login_required
def encaisser_examen_externe(request, demande_id):
    demande = get_object_or_404(DemandeExamenExterne, id=demande_id)
    taux = Decimal(str(ConfigurationHopital.get_taux()))
    
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None
    
    # CALCUL DU RESTE À PAYER
    # On récupère tous les paiements déjà effectués
    stats = demande.paiements.aggregate(
        total_verse=Sum('montant_verse'),  # 80% enregistrés pour l'hôpital
        total_commission=Sum('montant_commission'),  # 20% commission
        total_reduit=Sum('montant_reduction')
    )
    
    # Le total payé par le patient = montant_verse (80%) + montant_commission (20%)
    total_paye_par_patient = (stats['total_verse'] or 0) + (stats['total_commission'] or 0)
    
    # Reste à payer = total des examens - (ce que le patient a déjà payé + réductions)
    reste_a_payer = demande.total_a_payer - (total_paye_par_patient + (stats['total_reduit'] or 0))
    
    # Reste à payer pour l'hôpital (seulement les 80% restants)
    reste_a_payer_hopital = demande.total_a_payer - ((stats['total_verse'] or 0) + (stats['total_reduit'] or 0))

    if request.method == 'POST':
        devise = request.POST.get('devise') 
        montant_saisi = Decimal(request.POST.get('montant_verse', 0))
        reduction = Decimal(request.POST.get('montant_reduction', 0))
        
        # Conversion en USD si CDF
        montant_verse_usd = (montant_saisi / taux) if devise == 'CDF' else montant_saisi
        
        # Calcul des 80% et 20%
        montant_hopital = montant_verse_usd * Decimal('0.80')
        montant_commission = montant_verse_usd * Decimal('0.20')
        
        # VÉRIFICATION : Le total versé par le patient ne doit pas dépasser le reste à payer
        if (montant_verse_usd + reduction) > (reste_a_payer + Decimal('0.01')):
            return render(request, 'back-end/client/encaisser_examen.html', {
                'demande': demande, 
                'reste_a_payer': reste_a_payer, 
                'reste_a_payer_hopital': reste_a_payer_hopital,  # Pour affichage
                'taux': taux,
                'fonctionKey': fonctionKey,
                'prestations': demande.prestations.all(),
                'error': f"Le total dépasse le reste à payer ({reste_a_payer:.2f} $)."
            })

        # Enregistrement du paiement
        Paiement.objects.create(
            demande_examen_externe=demande,
            service='EXAMEN_EXTERNE',
            montant_verse=montant_hopital,  # 80% pour l'hôpital
            montant_reduction=reduction,
            montant_commission=montant_commission,  # 20% commission
            caissier=request.user,
            devise=devise
        )
        return redirect('liste_facturation')

    # Rendu initial
    return render(request, 'back-end/client/encaisser_examen.html', {
        'demande': demande,
        'reste_a_payer': reste_a_payer,  # Ce que le patient doit encore payer
        'reste_a_payer_hopital': reste_a_payer_hopital,  # Ce que l'hôpital doit encore recevoir
        'taux': taux, 
        'fonctionKey': fonctionKey,
        'prestations': demande.prestations.all()
    })

#
# ======================================================================================
# LISTE DE FACTURATION 
# ======================================================================================
@login_required
def liste_facturation(request):
    # Récupération du taux et conversion en float pour le calcul
    taux_val = ConfigurationHopital.get_taux()
    taux = float(taux_val) if taux_val else 1.0
    
    # Définition d'un champ décimal commun pour éviter les erreurs de type
    decimal_field = DecimalField(max_digits=12, decimal_places=2)

    # Calcul des totaux avec cast explicite pour chaque opération
    demandes = DemandeExamenExterne.objects.annotate(
        total_verse=Coalesce(
            Sum('paiements__montant_verse', output_field=decimal_field), 
            Value(0.0, output_field=decimal_field)
        ),
        total_reduit=Coalesce(
            Sum('paiements__montant_reduction', output_field=decimal_field), 
            Value(0.0, output_field=decimal_field)
        ),
        total_commission=Coalesce(
            Sum('paiements__montant_commission', output_field=decimal_field), 
            Value(0.0, output_field=decimal_field)
        )
    ).annotate(
        reste_usd=ExpressionWrapper(
            F('total_a_payer') - (F('total_verse') + F('total_reduit')),
            output_field=decimal_field
        )
    ).prefetch_related('prestations', 'client').order_by('-date_demande')
    # J'ai ajouté 'client' pour optimiser l'accès à client.medecin_demandeur

    # CALCUL DU TOTAL DES COMMISSIONS
    total_commissions = sum(float(d.total_commission) for d in demandes)

    # Récupération du rôle utilisateur
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None
    
    return render(request, 'back-end/client/liste_facturation.html', {
        'demandes': demandes,
        'total_commissions': total_commissions,
        'taux': taux,
        'fonctionKey': fonctionKey
    })

#
# ===============================================================================================
# IMPRIMER RESULTAT
# ===============================================================================================
@login_required
def imprimer_rapport_complet(request, demande_id):
    demande = get_object_or_404(DemandeExamenExterne, id=demande_id)
    
    # Récupération des paiements et résultats liés à cette demande
    paiements = demande.paiements.all()
    resultats = demande.resultats_examens.all()
    
    # Calcul des totaux avec Decimal pour la précision
    from decimal import Decimal
    
    total_verse = sum(p.montant_verse for p in paiements)  # Decimal
    total_commission = sum(p.montant_commission for p in paiements)  # Decimal
    total_reduction = sum(p.montant_reduction for p in paiements)  # Decimal
    total_paye = total_verse + total_commission  # Decimal
    
    # CALCUL DU RESTE À PAYER (tout en Decimal)
    reste_a_payer = demande.total_a_payer - total_paye - total_reduction
    
    # Taux de change
    taux = ConfigurationHopital.get_taux()
    
    return render(request, 'back-end/client/imprimer_rapport.html', {
        'demande': demande,
        'paiements': paiements,
        'resultats': resultats,
        'total_verse': total_verse,
        'total_commission': total_commission,
        'total_reduction': total_reduction,
        'total_paye': total_paye,
        'reste_a_payer': reste_a_payer,
        'taux': taux,
    })



#
# ==================================================================================================
# IMPRIMER ORDONNANCE 
# ==================================================================================================
@login_required
def imprimer_ordonnance_urgence(request, pk):
    ordonnance = get_object_or_404(
        Ordonnance.objects.select_related('consultation__triage__patient', 'consultation__medecin').prefetch_related('medicaments'),
        pk=pk
    )
    return render(request, 'back-end/medecin/imprimer_ordonnance.html', {'ord': ordonnance})

#
# ==============================================================================================
# MODIFICATION ORDONNACE D'URGENCE
# ==============================================================================================
@login_required
def modifier_ordonnance_urgence(request, pk):
    ordonnance = get_object_or_404(
        Ordonnance.objects.select_related('consultation__triage__patient', 'consultation__medecin'),
        pk=pk
    )

    if request.method == 'POST':
        form = OrdonnanceFormUrgence(request.POST, instance=ordonnance)
        if form.is_valid():
            form.save()
            return redirect('liste_ordonnances_urgence')
    else:
        form = OrdonnanceFormUrgence(instance=ordonnance)

    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None

    return render(request, 'back-end/medecin/modifier_ordonnance_urgence.html', {
        'form': form,
        'ordonnance': ordonnance,
        'fonctionKey': fonctionKey
    })

#
# ===================================================================================
# LISTE DES CONVENTIONNES PAR ENTREPRISE
# ===================================================================================
@login_required
def liste_conventionnes_par_entreprise(request):
    mois = timezone.now().month
    annee = timezone.now().year

    consultations = Consultation.objects.filter(
        triage__patient__type_patient='CONVENTIONNE',
        date_creation__year=annee,
        date_creation__month=mois
    ).select_related('triage__patient__entreprise').prefetch_related('examens__prestation')

    entreprises_data = {}

    for cons in consultations:
        patient = cons.triage.patient
        entreprise = patient.entreprise if patient.entreprise else None
        entreprise_nom = entreprise.nom if entreprise else "Sans entreprise"

        montant_total = sum(
            ex.prestation.prix * ex.quantite
            for ex in cons.examens.all()
            if ex.prestation and ex.prestation.prix
        )

        if entreprise_nom not in entreprises_data:
            entreprises_data[entreprise_nom] = {
                'patients': [],
                'somme': 0,
                'entreprise_obj': entreprise
            }

        entreprises_data[entreprise_nom]['patients'].append(patient)
        entreprises_data[entreprise_nom]['somme'] += montant_total

    # ✅ Mise à jour de la dette mensuelle dans Entreprise
    for data in entreprises_data.values():
        if data['entreprise_obj']:
            data['entreprise_obj'].dette_mensuelle = data['somme']
            data['entreprise_obj'].save()

    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None

    return render(request, 'back-end/entreprise/liste_conventionnes.html', {
        'entreprises_data': entreprises_data,
        'mois': mois,
        'annee': annee,
        'fonctionKey': fonctionKey
    })

#
# ==========================================================================================
# PAEIMENT PAR ENTREPRISE LA DETTE 
# ==========================================================================================
@login_required
def payer_dette_entreprise(request, entreprise_id):
    # 1. Récupération de l'objet
    entreprise = get_object_or_404(Entreprise, pk=entreprise_id)

    # 2. Traitement du formulaire POST
    if request.method == "POST":
        try:
            # On récupère les données brutes
            montant = Decimal(request.POST.get("montant", "0"))
            devise = request.POST.get("devise", "USD")
            reduction = Decimal(request.POST.get("reduction", "0"))

            # Création du paiement (le calcul de la dette est géré dans models.py)
            Paiement.objects.create(
                entreprise=entreprise,
                service="ENTREPRISE",
                montant_verse=montant,
                montant_reduction=reduction,
                devise=devise,
                caissier=request.user
            )

            messages.success(request, "Paiement enregistré avec succès.")
            return redirect('payer_dette_entreprise', entreprise_id=entreprise.id)

        except Exception as e:
            messages.error(request, f"Erreur lors du traitement : {str(e)}")
            return redirect('payer_dette_entreprise', entreprise_id=entreprise.id)

    # 3. Préparation du contexte (GET)
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None

    # On rafraîchit l'objet depuis la base pour être certain d'avoir la dernière dette
    entreprise.refresh_from_db()

    return render(request, 'back-end/entreprise/payer_dette.html', {
        'entreprise': entreprise,
        'dette': entreprise.dette_mensuelle,
        'fonctionKey': fonctionKey
    })

#
# ======================================================================================
# HISTORIQUE DE CHAQUE INFORMATIONS PAR ENTREPRISE 
# ======================================================================================
@login_required
def historique_entreprise(request, entreprise_id):
    entreprise = get_object_or_404(Entreprise, pk=entreprise_id)
    
    # Récupérer toutes les consultations des patients appartenant à cette entreprise
    # On suppose que ton modèle Patient a un ForeignKey vers Entreprise
    consultations = entreprise.patients.all().prefetch_related('consultations__paiements')
    
    # Récupérer l'historique complet des paiements de dette
    historique_paiements = entreprise.paiements.all().order_by('-date_paiement')
    
    return render(request, 'back-end/entreprise/historique.html', {
        'entreprise': entreprise,
        'consultations': consultations,
        'historique_paiements': historique_paiements
    })

#
# ========================================================================================
# LISTE DE PATIENTS FIDELE POUR VOIR LES DETTES
# =========================================================================================
@login_required
def liste_patients_fideles(request):
    # 1. Traitement du paiement (POST)
    if request.method == 'POST':
        try:
            consultation_id = request.POST.get('consultation_id')
            montant_verse = Decimal(request.POST.get('montant', 0))
            reduction = Decimal(request.POST.get('reduction', 0))
            devise = request.POST.get('devise', 'USD')
            
            cons = Consultation.objects.get(id=consultation_id)
            
            # Conversion en USD si le paiement est en CDF
            montant_en_usd = montant_verse
            if devise == 'CDF':
                taux = ConfigurationHopital.get_taux()
                montant_en_usd = montant_verse / taux

            # Création du paiement lié à CETTE consultation
            Paiement.objects.create(
                consultation=cons,
                patient=cons.triage.patient,
                service='CONSULTATION',
                montant_verse=montant_en_usd,
                montant_reduction=reduction,
                devise=devise,
                date_paiement=timezone.now(),
                caissier=request.user,
            )
            messages.success(request, f"Paiement de {montant_verse} {devise} enregistré pour {cons.triage.patient.noms}.")
            return redirect('liste_patients_fideles')
        except Exception as e:
            messages.error(request, f"Erreur lors du paiement : {e}")

    # 2. Préparation des données pour l'affichage
    mois = timezone.now().month
    annee = timezone.now().year

    consultations = Consultation.objects.filter(
        triage__patient__type_patient='FIDELE',
        date_creation__year=annee,
        date_creation__month=mois
    ).prefetch_related('paiements', 'examens__prestation') 

    patients_data = []
    for cons in consultations:
        patient = cons.triage.patient
        # Calcul du coût total des prestations pour cette consultation
        montant_total = sum(
            ex.prestation.prix * ex.quantite 
            for ex in cons.examens.all() 
            if ex.prestation
        )
        
        # Calcul du total payé + remise via related_name 'paiements'
        totaux = cons.paiements.aggregate(
            paye=Sum('montant_verse'), 
            remise=Sum('montant_reduction')
        )
        
        paye = totaux['paye'] or 0
        remise = totaux['remise'] or 0
        reste_a_payer = montant_total - (paye + remise)

        patients_data.append({
            'consultation_id': cons.id,
            'patient': patient,
            'montant_total': montant_total,
            'reste_a_payer': max(Decimal('0.00'), reste_a_payer)
        })

    # 3. Vérification des droits
    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None

    # 4. Rendu avec TOUTES les variables nécessaires
    return render(request, 'back-end/patient/liste_fideles.html', {
        'patients_data': patients_data,
        'mois': mois,
        'annee': annee,
        'fonctionKey': fonctionKey
    })


#
# ================================================================================================
# PRESCRIRE ORDONNANCE POUR LE CLIENT EXTERNE 
# ================================================================================================
@login_required
def prescrire_ordonnance_client_externe(request, client_id):
    """
    Vue dédiée à la prescription pour les clients externes.
    Utilise le suffixe _externe pour éviter tout conflit avec les patients internes.
    """
    # Récupération du client externe
    client = get_object_or_404(ClientExterne, id=client_id)
    
    if request.method == 'POST':
        try:
            # 1. Création de l'en-tête de l'ordonnance
            ordonnance = OrdonnanceExterne.objects.create(
                client=client,
                medecin=request.user,
                note_globale=request.POST.get('note_globale', '').strip()
            )
            
            # 2. Récupération des données du formulaire dynamique
            designations = request.POST.getlist('designation[]')
            posologies = request.POST.getlist('posologie[]')
            quantites = request.POST.getlist('quantite[]')
            
            # 3. Enregistrement des items (médicaments/examens)
            # On boucle sur la longueur de la liste la plus longue (designations)
            for i in range(len(designations)):
                designation = designations[i].strip()
                if designation: # On n'enregistre que si le nom n'est pas vide
                    OrdonnanceItem.objects.create(
                        ordonnance=ordonnance,
                        designation=designation,
                        posologie=posologies[i].strip() if i < len(posologies) else "",
                        quantite=quantites[i].strip() if i < len(quantites) else ""
                    )
            
            messages.success(request, f"Ordonnance enregistrée pour {client.noms}.")
            # Redirection vers la fiche du client externe (ajuste le nom selon ton projet)
            return redirect('detail_client_externe', client_id=client.id)
            
        except Exception as e:
            messages.error(request, f"Une erreur est survenue lors de l'enregistrement : {e}")
            return render(request, 'back-end/client/prescrire.html', {'client': client})

    role = Fonction.objects.filter(userKey=request.user).first()
    fonctionKey = role.fonctionKey.roleName if role and role.fonctionKey else None

    # Si GET, on affiche simplement la page de prescription
    return render(request, 'back-end/client/prescrire_ordonnance_client_externe.html', {'client': client , 'fonctionKey' : fonctionKey})

#
# ==========================================================================================================
# DETAIL CLIENT EXTERNE
# ===========================================================================================================
@login_required
def detail_client_externe(request, client_id):
    # 1. Récupération du client
    client = get_object_or_404(ClientExterne, id=client_id)
    
    # 2. Récupération du rôle de l'utilisateur pour la sidebar/header
    role_obj = Fonction.objects.filter(userKey=request.user).first()
    fonction_key = role_obj.fonctionKey.roleName if role_obj and role_obj.fonctionKey else "Utilisateur"
    
    # 3. Récupération optionnelle des ordonnances liées à ce client
    # Cela te permettra d'afficher la liste des ordonnances sur la page de détail
    ordonnances = client.ordonnances_externes.all()

    context = {
        'client': client,
        'fonctionKey': fonction_key,
        'ordonnances': ordonnances,
    }
    
    return render(request, 'back-end/client/detail_client.html', context)

#
# ==========================================================================================================
# 
# ===========================================================================================================
@login_required
def liste_ordonnances_externes_client(request):
    # Récupère toutes les ordonnances, de la plus récente à la plus ancienne
    ordonnances = OrdonnanceExterne.objects.all().order_by('-date_creation')
    
    # Récupération du rôle pour le menu
    role_obj = Fonction.objects.filter(userKey=request.user).first()
    fonction_key = role_obj.fonctionKey.roleName if role_obj and role_obj.fonctionKey else "Utilisateur"
    
    return render(request, 'back-end/client/liste_ordonnances_client.html', {
        'ordonnances': ordonnances,
        'fonctionKey': fonction_key
    })


#
# ===========================================================================================================
# CONSULTATION ORDONNANCE EXTERNE 
# ============================================================================================================
@login_required
def consulter_ordonnance_externe(request, ordonnance_id):
    # 1. Récupération de l'ordonnance
    ordonnance = get_object_or_404(OrdonnanceExterne, id=ordonnance_id)
    
    # 2. Récupération du rôle pour le menu
    role_obj = Fonction.objects.filter(userKey=request.user).first()
    fonction_key = role_obj.fonctionKey.roleName if role_obj and role_obj.fonctionKey else "Utilisateur"
    
    context = {
        'ordonnance': ordonnance,
        'fonctionKey': fonction_key,
    }
    
    # 3. Retourne le template de consultation
    return render(request, 'back-end/client/consulter_ordonnance.html', context)

#
# ============================================================================================================
# MODIFICATION DE L'HOSPITALISATION 
# ============================================================================================================
@login_required
def modifier_hospitalisation_view(request, hospitalisation_id):
    # 1. Récupérer l'hospitalisation
    hospitalisation = get_object_or_404(Hospitalisation, id=hospitalisation_id)
    
    if request.method == 'POST':
        try:
            # Récupération des données du formulaire
            nouveau_lit_id = request.POST.get('lit_id')
            nouveau_motif = request.POST.get('motif_admission')
            nouveau_statut = request.POST.get('statut')
            nouvelle_date = request.POST.get('date_entree')
            
            # Gestion des lits : Si le lit change
            if int(nouveau_lit_id) != hospitalisation.lit.id:
                # Libérer l'ancien lit
                ancien_lit = hospitalisation.lit
                ancien_lit.est_occupe = False
                ancien_lit.save()
                
                # Occuper le nouveau lit
                nouveau_lit = Lit.objects.get(id=nouveau_lit_id)
                nouveau_lit.est_occupe = True
                nouveau_lit.save()
                
                hospitalisation.lit = nouveau_lit
            
            # Mise à jour des autres champs
            hospitalisation.date_entree = nouvelle_date
            hospitalisation.motif_admission = nouveau_motif
            hospitalisation.statut = nouveau_statut
            hospitalisation.save()
            
            messages.success(request, "Hospitalisation mise à jour avec succès.")
            return redirect('liste_hospitalisations')
            
        except Exception as e:
            messages.error(request, f"Erreur lors de la modification : {str(e)}")

    # 2. Récupération des lits pour le template
    # On prend tous les lits libres OU le lit actuel du patient
    lits = Lit.objects.filter(est_occupe=False) | Lit.objects.filter(id=hospitalisation.lit.id)

    # 3. Gestion des droits d'accès (ton système de rôle)
    role_obj = Fonction.objects.filter(userKey=request.user).first()
    fonction_key = role_obj.fonctionKey.roleName if role_obj and role_obj.fonctionKey else "Utilisateur"

    return render(request, 'back-end/hospitalisation/modifier_hospitalisation.html', {
        'hosp': hospitalisation,
        'lits': lits,
        'fonctionKey': fonction_key
    })


# 
# =========================================================================================
# ENREGISTRE CATEGORIE
# =========================================================================================
@login_required
def ajouter_categorie(request):
    if request.method == 'POST':
        form = CategorieForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('liste_categories') # Remplace par l'URL de ta liste
    else:
        form = CategorieForm()

    role_obj = Fonction.objects.filter(userKey=request.user).first()
    fonction_key = role_obj.fonctionKey.roleName if role_obj and role_obj.fonctionKey else "Utilisateur"
    
    return render(request, 'back-end/materiel/ajouter_categorie.html', {'form': form, 'fonctionKey':fonction_key})

# 
# ==========================================================================================
# LISTE DE CATEGORIE
# ==========================================================================================
@login_required
def liste_categories(request):
    # Récupère toutes les catégories enregistrées dans la base de données
    categories = CategorieEquipement.objects.all()

    role_obj = Fonction.objects.filter(userKey=request.user).first()
    fonction_key = role_obj.fonctionKey.roleName if role_obj and role_obj.fonctionKey else "Utilisateur"
    
    context = {
        'categories': categories ,
        'fonctionKey' : fonction_key
    }
    return render(request, 'back-end/materiel/liste_categories.html', context)


#
# ==========================================================================================
# ENREGISTRE EQUIPEMENT
# ==========================================================================================
@login_required
def ajouter_equipement(request):
    if request.method == 'POST':
        form = EquipementForm(request.POST)
        if form.is_valid():
            form.save() # Enregistre l'équipement avec sa catégorie choisie
            return redirect('liste_equipements')
    else:
        form = EquipementForm()
    
    role_obj = Fonction.objects.filter(userKey=request.user).first()
    fonction_key = role_obj.fonctionKey.roleName if role_obj and role_obj.fonctionKey else "Utilisateur"

    return render(request, 'back-end/materiel/ajouter_equipement.html', {'form': form , 'fonctionKey' : fonction_key})

#
# ===============================================================================================
# LISTE DES EQUIPEMENT 
# ================================================================================================
@login_required
def liste_equipements(request):
    # Récupération des équipements
    equipements = Equipement.objects.all().order_by('-id')
    
    # Gestion de la fonction/rôle utilisateur
    role_obj = Fonction.objects.filter(userKey=request.user).first()
    fonction_key = role_obj.fonctionKey.roleName if role_obj and role_obj.fonctionKey else "Utilisateur"
    
    context = {
        'equipements': equipements,
        'fonctionKey': fonction_key
    }
    return render(request, 'back-end/materiel/liste_equipements.html', context)
#
# ==================================================================================================
# ENREGISTRES LES ARCHIVES DES PATIENTS
# ===================================================================================================
@login_required
def uploader_archive_pdf(request, patient_id):
    patient = get_object_or_404(Patient, id=patient_id)
    
    if request.method == 'POST':
        # Le formulaire reçoit POST et FILES pour intercepter le document PDF
        form = PatientArchiveForm(request.POST, request.FILES)
        if form.is_valid():
            archive = form.save(commit=False)
            archive.patient = patient
            archive.archived_by = request.user
            archive.save()
            
            messages.success(request, f"Le dossier scanné de {patient.noms} a été archivé avec succès !")
            # Adapte 'detail_patient' avec le nom de ta vue de redirection réelle
            return redirect('liste_archives_patient', patient_id=patient.id) 
    else:
        form = PatientArchiveForm()
        
    # Gestion de ton système de rôles utilisateur pour la sidebar
    role_obj = Fonction.objects.filter(userKey=request.user).first()
    fonction_key = role_obj.fonctionKey.roleName if role_obj and role_obj.fonctionKey else "Utilisateur"

    return render(request, 'back-end/archives/uploader_archive.html', {
        'form': form,
        'patient': patient, 
        'fonctionKey': fonction_key
    })


#
# ====================================================================================================
# LISTES DES ARCHIVES 
# ====================================================================================================
@login_required
def liste_archives_patient(request, patient_id):
    patient = get_object_or_404(Patient, id=patient_id)
    
    # On récupère toutes les archives associées à ce patient
    archives = PatientArchive.objects.filter(patient=patient).order_by('-archived_at')
    
    # Récupération du rôle pour la sidebar
    role_obj = Fonction.objects.filter(userKey=request.user).first()
    fonction_key = role_obj.fonctionKey.roleName if role_obj and role_obj.fonctionKey else "Utilisateur"

    return render(request, 'back-end/archives/liste_archives.html', {
        'patient': patient,
        'archives': archives,
        'fonctionKey': fonction_key
    })

# 
# ==================================================================================================
# LISTE DES ARCHIVES POUR TOUS
# ==================================================================================================
@login_required
def toutes_les_archives(request):
    query = request.GET.get('q', '') # Récupère la recherche depuis la barre de recherche
    
    if query:
        # Recherche par nom du patient
        archives = PatientArchive.objects.filter(
            patient__noms__icontains=query
        ).order_by('-archived_at')
    else:
        # Affiche toutes les archives par défaut
        archives = PatientArchive.objects.all().order_by('-archived_at')
    
    # Récupération du rôle pour la sidebar (Médecin, Infirmier, etc.)
    role_obj = Fonction.objects.filter(userKey=request.user).first()
    fonction_key = role_obj.fonctionKey.roleName if role_obj and role_obj.fonctionKey else "Utilisateur"

    return render(request, 'back-end/archives/toutes_les_archives.html', {
        'archives': archives,
        'query': query,
        'fonctionKey': fonction_key
    })

#
# ========================================================================================================
# LISTE DES DIALYSES ET ENREGISTREMENTS DE LA DIALYSE 
# ========================================================================================================
@login_required
def prescriptions_dialyse_list(request):
    q = request.GET.get("q", "").strip()
    patient_search = request.GET.get("patient_search", "").strip()

    prescriptions = (
        PrescriptionDialyse.objects
        .select_related("patient", "prestation")
        .filter(prestation__categorie="DIALYSE")  # ← filtre ajouté ici
        .order_by("-date_debut")
    )

    if q:
        prescriptions = prescriptions.filter(
            Q(nom_patient_externe__icontains=q) |
            Q(patient__noms__icontains=q) |
            Q(prestation__libelle__icontains=q) |
            Q(telephone_patient_externe__icontains=q)
        )

    patients_all = Patient.objects.all().order_by("noms")
    patients_filtered = patients_all
    if patient_search:
        patients_filtered = patients_all.filter(noms__icontains=patient_search)

    paginator = Paginator(prescriptions, 10)
    page_number = request.GET.get("page")
    prescriptions_page = paginator.get_page(page_number)

    if request.method == "POST":
        form = PrescriptionDialyseForm(
            request.POST,
            patient_queryset=patients_all
        )
        if form.is_valid():
            obj = form.save(commit=False)
            obj.statut = "EN_ATTENTE_PAIEMENT"
            obj.save()
            messages.success(request, "Prescription de dialyse enregistrée avec succès.")
            return redirect(f"{reverse('prescriptions_dialyse')}?q={q}&patient_search={patient_search}")
        else:
            messages.error(request, "Veuillez corriger les erreurs du formulaire.")
    else:
        form = PrescriptionDialyseForm(
            patient_queryset=patients_filtered
        )
        if patient_search:
            form.fields["patient_search"].initial = patient_search

    role_obj = (
        Fonction.objects
        .filter(userKey=request.user)
        .select_related("fonctionKey")
        .first()
    )
    fonction_key = role_obj.fonctionKey.roleName if role_obj and role_obj.fonctionKey else "Utilisateur"

    context = {
        "form": form,
        "prescriptions": prescriptions_page,
        "fonctionKey": fonction_key,
        "q": q,
        "patient_search": patient_search,
    }
    return render(request, "back-end/dialyse/prescriptions_list.html", context)

#
# ============================================================================================================
#  MODIFICATION DE LA PRESCRIPTION DE LA DIALYSE
# ============================================================================================================
@login_required
def modifier_prescription_dialyse(request, pk):
    prescription = get_object_or_404(PrescriptionDialyse, pk=pk)

    role_obj = Fonction.objects.filter(userKey=request.user).select_related("fonctionKey").first()
    fonction_key = role_obj.fonctionKey.roleName if role_obj and role_obj.fonctionKey else "Utilisateur"

    if request.method == "POST":
        form = PrescriptionDialyseForm(request.POST, instance=prescription)
        if form.is_valid():
            try:
                with transaction.atomic():
                    obj = form.save(commit=False)
                    obj.full_clean()  # valide les contraintes du modèle (patient vs externe)
                    obj.save()
                messages.success(request, "Prescription de dialyse modifiée avec succès.")
                return redirect("prescriptions_dialyse")
            except ValidationError as e:
                # e peut être un dict ou une liste d'erreurs
                if isinstance(e, dict):
                    for field, errors in e.items():
                        if field == "__all__":
                            for err in errors:
                                form.add_error(None, err)
                        else:
                            form.add_error(field, errors)
                else:
                    form.add_error(None, e)
                messages.error(request, "Veuillez corriger les erreurs du formulaire.")
        else:
            messages.error(request, "Veuillez corriger les erreurs du formulaire.")
    else:
        form = PrescriptionDialyseForm(instance=prescription)

    context = {
        "form": form,
        "prescription": prescription,
        "fonctionKey": fonction_key,
    }
    return render(request, "back-end/dialyse/prescription_edit.html", context)
#
# =================================================================================================================
# PAIEMENT DE LA DIALYSE
# ==================================================================================================================
@login_required
def payer_prescription_dialyse(request, pk):
    prescription = get_object_or_404(PrescriptionDialyse, pk=pk)
    role_obj = Fonction.objects.filter(userKey=request.user).first()
    fonction_key = role_obj.fonctionKey.roleName if role_obj and role_obj.fonctionKey else "Utilisateur"
    taux = Decimal(str(ConfigurationHopital.get_taux()))

    if prescription.statut == "PAYEE":
        messages.info(request, "Cette prescription est déjà soldée.")
        return redirect("prescriptions_dialyse")

    def get_totaux(prescription_obj):
        paiements = Paiement.objects.filter(prescription_dialyse=prescription_obj)
        total_verse = paiements.aggregate(total=Sum("montant_verse"))["total"] or Decimal("0.00")
        total_reduction = paiements.aggregate(total=Sum("montant_reduction"))["total"] or Decimal("0.00")
        return total_verse, total_reduction

    montant_total_prescription = Decimal(str(getattr(prescription.prestation, "prix", Decimal("0.00"))))
    total_verse_usd, total_reduction_usd = get_totaux(prescription)
    reste_initial = (montant_total_prescription - total_verse_usd - total_reduction_usd).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    if request.method == "POST":
        form = PaiementDialyseForm(request.POST)

        if form.is_valid():
            montant_verse = form.cleaned_data["montant_verse"] or Decimal("0.00")
            montant_reduction = form.cleaned_data["montant_reduction"] or Decimal("0.00")
            devise = form.cleaned_data["devise"]

            if devise == "CDF":
                montant_verse_usd = (montant_verse / taux).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                reduction_usd = (montant_reduction / taux).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            else:
                montant_verse_usd = montant_verse.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                reduction_usd = montant_reduction.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

            if montant_verse_usd <= 0:
                form.add_error("montant_verse", "Le montant versé doit être supérieur à zéro.")
            elif montant_reduction < 0:
                form.add_error("montant_reduction", "La réduction ne peut pas être négative.")
            elif montant_verse_usd > reste_initial:
                form.add_error("montant_verse", f"Le montant versé dépasse le solde restant : {reste_initial} USD.")
            elif reduction_usd > (reste_initial - montant_verse_usd):
                form.add_error("montant_reduction", "La réduction dépasse le montant encore disponible.")
            else:
                with transaction.atomic():
                    prescription_locked = PrescriptionDialyse.objects.select_for_update().select_related("prestation").get(pk=pk)

                    if prescription_locked.statut == "PAYEE":
                        messages.info(request, "Cette prescription est déjà soldée.")
                        return redirect("prescriptions_dialyse")

                    montant_total_locked = Decimal(str(getattr(prescription_locked.prestation, "prix", Decimal("0.00"))))
                    total_verse_locked, total_reduction_locked = get_totaux(prescription_locked)
                    reste_actuel = (montant_total_locked - total_verse_locked - total_reduction_locked).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

                    if montant_verse_usd > reste_actuel:
                        form.add_error("montant_verse", f"Le montant versé dépasse le solde restant : {reste_actuel} USD.")
                    elif reduction_usd > (reste_actuel - montant_verse_usd):
                        form.add_error("montant_reduction", "La réduction dépasse le montant encore disponible.")
                    else:
                        paiement = form.save(commit=False)
                        paiement.service = "DIALYSE"
                        paiement.prescription_dialyse = prescription_locked
                        paiement.caissier = request.user
                        paiement.montant_verse = montant_verse.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                        paiement.montant_reduction = montant_reduction.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                        paiement.devise = devise
                        paiement.reste_a_payer = max(Decimal("0.00"), reste_actuel - montant_verse_usd - reduction_usd)
                        paiement.save()

                        if paiement.reste_a_payer <= 0:
                            prescription_locked.statut = "PAYEE"
                            prescription_locked.save(update_fields=["statut"])

                        messages.success(request, "Paiement enregistré avec succès.")
                        return redirect("prescriptions_dialyse")
        else:
            messages.error(request, "Veuillez corriger les erreurs du formulaire.")
    else:
        form = PaiementDialyseForm(initial={"devise": "USD", "montant_reduction": Decimal("0.00")})

    return render(request, "back-end/dialyse/paiement_dialyse.html", {
        "form": form,
        "prescription": prescription,
        "fonctionKey": fonction_key,
        "taux": taux,
        "montant_total_prescription": montant_total_prescription,
        "total_verse_usd": total_verse_usd,
        "total_reduction_usd": total_reduction_usd,
        "reste_initial": reste_initial,
    })

#
# ==================================================================================================================
# DETAILS DE LA DIALYSE
# ===================================================================================================================
@login_required
def prescription_dialyse_detail(request, pk):
    prescription = get_object_or_404(
        PrescriptionDialyse.objects.select_related("patient", "prestation"),
        pk=pk
    )

    role_obj = (
        Fonction.objects
        .filter(userKey=request.user)
        .select_related("fonctionKey")
        .first()
    )
    fonction_key = role_obj.fonctionKey.roleName if role_obj and role_obj.fonctionKey else "Utilisateur"

    paiements_qs = prescription.paiements.filter(service="DIALYSE")
    total_paye = paiements_qs.aggregate(total=Sum("montant_verse"))["total"] or 0
    total_reduction = paiements_qs.aggregate(total=Sum("montant_reduction"))["total"] or 0

    montant_total = prescription.montant_total or 0
    total_net = total_paye + total_reduction
    reste_a_payer = max(montant_total - total_net, 0)

    can_create_seance = total_net > 0

    context = {
        "prescription": prescription,
        "fonctionKey": fonction_key,
        "total_paye": total_paye,
        "total_reduction": total_reduction,
        "reste_a_payer": reste_a_payer,
        "can_create_seance": can_create_seance,
    }
    return render(request, "back-end/dialyse/prescription_detail.html", context)
#
# =====================================================================================================================
#  CREATION DE LA PREMIERE SEANCE DIALYSE PAR LE TECHNICIEN BIOMEDICAL
# =====================================================================================================================
@login_required
def seance_dialyse_create(request, pk):
    prescription = get_object_or_404(
        PrescriptionDialyse.objects.select_related("patient", "prestation"),
        pk=pk
    )

    role_obj = (
        Fonction.objects
        .filter(userKey=request.user)
        .select_related("fonctionKey")
        .first()
    )
    fonction_key = role_obj.fonctionKey.roleName if role_obj and role_obj.fonctionKey else "Utilisateur"

    if request.method == "POST":
        form = SeanceDialyseForm(request.POST)
        if form.is_valid():
            seance = form.save(commit=False)
            seance.prescription = prescription

            dernier_numero = (
                SeanceDialyse.objects.filter(prescription=prescription)
                .aggregate(max_num=Max("numero_seance"))["max_num"] or 0
            )
            seance.numero_seance = dernier_numero + 1

            seance.save()
            messages.success(request, "Séance de dialyse créée avec succès.")
            return redirect("liste_seances_dialyse")
    else:
        form = SeanceDialyseForm(initial={
            "statut": "PLANIFIEE",
            "duree_prevue_minutes": getattr(prescription, "duree_seance_minutes", None),
            "poids_cible_fin_seance_kg": getattr(prescription, "objectif_poids_sec_kg", None),
        })

    return render(
        request,
        "back-end/dialyse/seance_create.html",
        {
            "form": form,
            "prescription": prescription,
            "fonctionKey": fonction_key,
        }
    )
#
# ========================================================================================================
# MODIFICATION DE LA SEANCE 
# ========================================================================================================
@login_required
def seance_dialyse_update(request, pk, seance_id):
    prescription = get_object_or_404(
        PrescriptionDialyse.objects.select_related("patient", "prestation"),
        pk=pk
    )

    seance = get_object_or_404(
        SeanceDialyse.objects.select_related("prescription"),
        pk=seance_id,
        prescription=prescription
    )

    role_obj = (
        Fonction.objects
        .filter(userKey=request.user)
        .select_related("fonctionKey")
        .first()
    )
    fonction_key = role_obj.fonctionKey.roleName if role_obj and role_obj.fonctionKey else "Utilisateur"

    if request.method == "POST":
        form = SeanceDialyseForm(request.POST, instance=seance)
        if form.is_valid():
            seance = form.save(commit=False)
            seance.prescription = prescription
            seance.numero_seance = seance.numero_seance or 1
            seance.save()
            messages.success(request, "Séance de dialyse modifiée avec succès.")
            return redirect("liste_seances_dialyse")
    else:
        form = SeanceDialyseForm(instance=seance)

    return render(
        request,
        "back-end/dialyse/seance_update.html",
        {
            "form": form,
            "prescription": prescription,
            "seance": seance,
            "fonctionKey": fonction_key,
        }
    )
#
# ==============================================================================================================
# LISTE DES SEANCES DIALYSES
# ==============================================================================================================
@login_required
def liste_seances_dialyse(request):
    q = request.GET.get("q", "").strip()

    queryset = (
        SeanceDialyse.objects
        .select_related("prescription", "prescription__patient", "prescription__prestation")
        .order_by("-date_heure_debut")
    )

    if q:
        queryset = queryset.filter(
            Q(prescription__patient__noms__icontains=q) |
            Q(prescription__nom_patient_externe__icontains=q) |
            Q(prescription__prestation__libelle__icontains=q) |
            Q(numero_seance__icontains=q) |
            Q(machine__icontains=q) |
            Q(filtre__icontains=q) |
            Q(anticoagulant__icontains=q)
        )

    paginator = Paginator(queryset, 10)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    role_obj = (
        Fonction.objects
        .filter(userKey=request.user)
        .select_related("fonctionKey")
        .first()
    )
    fonction_key = role_obj.fonctionKey.roleName if role_obj and role_obj.fonctionKey else "Utilisateur"

    return render(request, "back-end/dialyse/seance_list.html", {
        "page_obj": page_obj,
        "q": q,
        "fonctionKey": fonction_key,
    })

#
# ========================================================================================================================
# PARAMETRAGE DES SEANCE DIALYSE PAR L'INFIRMIER 
# ========================================================================================================================
@login_required
def ajouter_parametrage_seance(request, seance_id):
    seance = get_object_or_404(SeanceDialyse, pk=seance_id)

    if request.method == "POST":
        minute_debut = request.POST.get("minute_debut")
        minute_fin = request.POST.get("minute_fin")
        debit_sang_ml_min = request.POST.get("debit_sang_ml_min")
        debit_dialysat_ml_min = request.POST.get("debit_dialysat_ml_min")
        pression_arterielle = request.POST.get("pression_arterielle")
        pression_veineuse = request.POST.get("pression_veineuse")
        temperature_liquide = request.POST.get("temperature_liquide")
        remarques = request.POST.get("remarques")

        if not minute_debut or not minute_fin:
            messages.error(request, "Les minutes de début et de fin sont obligatoires.")
            return redirect("ajouter_parametrage_seance", seance_id=seance.id)

        ParametrageSeance.objects.create(
            seance=seance,
            minute_debut=int(minute_debut),
            minute_fin=int(minute_fin),
            debit_sang_ml_min=int(debit_sang_ml_min) if debit_sang_ml_min else None,
            debit_dialysat_ml_min=int(debit_dialysat_ml_min) if debit_dialysat_ml_min else None,
            pression_arterielle=pression_arterielle or None,
            pression_veineuse=pression_veineuse or None,
            temperature_liquide=temperature_liquide if temperature_liquide else None,
            remarques=remarques or "",
        )

        if seance.statut == "PLANIFIEE":
            seance.statut = "EN_COURS"
            seance.save()

        messages.success(request, "Paramétrage enregistré avec succès.")
        return redirect("liste_parametrages_seance", seance_id=seance.id)
    
    role_obj = (
            Fonction.objects
            .filter(userKey=request.user)
            .select_related("fonctionKey")
            .first()
        )
    fonction_key = role_obj.fonctionKey.roleName if role_obj and role_obj.fonctionKey else "Utilisateur"
    return render(request, "back-end/dialyse/parametrage_form.html", {"seance": seance, 'fonctionKey':fonction_key}) 
#
# =================================================================================================================================
# LISTE DE PARAMETRAGE
# =================================================================================================================================
@login_required
def liste_parametrages_seance(request, seance_id):
    seance = get_object_or_404(
        SeanceDialyse.objects.prefetch_related("parametrages"),
        pk=seance_id
    )
    role_obj = (
                Fonction.objects
                .filter(userKey=request.user)
                .select_related("fonctionKey")
                .first()
            )
    fonction_key = role_obj.fonctionKey.roleName if role_obj and role_obj.fonctionKey else "Utilisateur"
    return render(request, "back-end/dialyse/parametrage_list.html", {"seance": seance, 'fonctionKey':fonction_key})


#
# ===============================================================================================================================
# AJOUTER CONSOMMATION SEANCE PAR LE TECHNICIEN
# =================================================================================================================================
@login_required
def ajouter_consommation_seance(request, seance_id):
    seance = get_object_or_404(SeanceDialyse, pk=seance_id)

    if request.method == "POST":
        form = ConsommationSeanceForm(request.POST)
        if form.is_valid():
            consommation = form.save(commit=False)
            consommation.seance = seance
            consommation.save()
            messages.success(request, "Consommation enregistrée avec succès.")
            return redirect("liste_consommations_seance", seance_id=seance.id)
    else:
        form = ConsommationSeanceForm()
    role_obj = (
                    Fonction.objects
                    .filter(userKey=request.user)
                    .select_related("fonctionKey")
                    .first()
                )
    fonction_key = role_obj.fonctionKey.roleName if role_obj and role_obj.fonctionKey else "Utilisateur"
    return render(
        request,
        "back-end/dialyse/consommation_form.html",
        {
            "form": form,
            "seance": seance,
            'fonctionKey': fonction_key
        }
    )

#
# =========================================================================================================================
# LISTE DES CONSOMMATION
# =========================================================================================================================
@login_required
def liste_consommations_seance(request, seance_id):
    seance = get_object_or_404(SeanceDialyse, pk=seance_id)
    consommations = seance.consommations.select_related("consommable", "prestation").all()
    role_obj = (
                        Fonction.objects
                        .filter(userKey=request.user)
                        .select_related("fonctionKey")
                        .first()
                    )
    fonction_key = role_obj.fonctionKey.roleName if role_obj and role_obj.fonctionKey else "Utilisateur"
    return render(
        request,
        "back-end/dialyse/consommation_list.html",
        {
            "seance": seance,
            "consommations": consommations,
            'fonctionKey' : fonction_key
        }
    )


#
# =======================================================================================================
#  AJOUTE CONSOMMABLE DIALYSE
# =======================================================================================================
@login_required
def ajouter_consommable_dialyse(request):
    if request.method == "POST":
        form = ConsommableDialyseForm(request.POST)
        if form.is_valid():
            consommable = form.save(commit=False)
            consommable.userConsommableDialyse = request.user
            consommable.save()
            messages.success(request, "Consommable enregistré avec succès.")
            return redirect("liste_consommables_dialyse")
    else:
        form = ConsommableDialyseForm()

    role_obj = (
        Fonction.objects
        .filter(userKey=request.user)
        .select_related("fonctionKey")
        .first()
    )
    fonction_key = role_obj.fonctionKey.roleName if role_obj and role_obj.fonctionKey else "Utilisateur"

    return render(
        request,
        "back-end/dialyse/consommable_dialyse.html",
        {"form": form, "fonctionKey": fonction_key},
    )
#
# ============================================================================================================================
# LISTE DES CONSOMMATIONS DIALYSE
# ============================================================================================================================
@login_required
def liste_consommables_dialyse(request):
    consommables = ConsommableDialyse.objects.all()
    role_obj = (
                                Fonction.objects
                                .filter(userKey=request.user)
                                .select_related("fonctionKey")
                                .first()
                            )
    fonction_key = role_obj.fonctionKey.roleName if role_obj and role_obj.fonctionKey else "Utilisateur"
    return render(
        request,
        "back-end/dialyse/consommable_dialyse_list.html",
        {"consommables": consommables , 
         'fonctionKey': fonction_key}, 
    )

#
# =================================================================================================================================
# MODIFICATION DE CONCOMMATIONS DIALYSE
# =================================================================================================================================
@login_required
def modifier_consommable_dialyse(request, consommable_id):
    consommable = get_object_or_404(ConsommableDialyse, pk=consommable_id)

    if request.method == "POST":
        form = ConsommableDialyseForm(request.POST, instance=consommable)
        if form.is_valid():
            consommable_modifie = form.save(commit=False)
            consommable_modifie.userConsommableDialyse = request.user
            consommable_modifie.save()
            messages.success(request, "Consommable modifié avec succès.")
            return redirect("liste_consommables_dialyse")
    else:
        form = ConsommableDialyseForm(instance=consommable)

    role_obj = (
        Fonction.objects
        .filter(userKey=request.user)
        .select_related("fonctionKey")
        .first()
    )
    fonction_key = role_obj.fonctionKey.roleName if role_obj and role_obj.fonctionKey else "Utilisateur"

    return render(
        request,
        "back-end/dialyse/consommable_modifier_dialyse.html",
        {
            "form": form,
            "fonctionKey": fonction_key,
            "consommable": consommable,
        },
    )


#
# =======================================================================================================================
# ENREGISTREMENT DES INCIDENT PAR L'INFIRMIER
# =======================================================================================================================
@login_required
def ajouter_incident_dialyse(request, seance_id):
    seance = get_object_or_404(SeanceDialyse, pk=seance_id)

    if request.method == "POST":
        form = IncidentDialyseForm(request.POST)
        if form.is_valid():
            incident = form.save(commit=False)
            incident.seance = seance
            incident.userIncidentDialyse = request.user
            incident.soignant = request.user.get_full_name() or request.user.username
            incident.save()
            messages.success(request, "Incident enregistré avec succès.")
            return redirect("liste_incidents_dialyse")
    else:
        form = IncidentDialyseForm()

    role_obj = (
        Fonction.objects.filter(userKey=request.user)
        .select_related("fonctionKey")
        .first()
    )
    fonction_key = role_obj.fonctionKey.roleName if role_obj and role_obj.fonctionKey else "Utilisateur"

    return render(
        request,
        "back-end/dialyse/incident_form.html",
        {"form": form, "seance": seance, "fonctionKey": fonction_key},
    )

# 
# =============================================================================================================================
# LISTE INCIDENTS 
# =============================================================================================================================
@login_required
def liste_incidents_dialyse(request):
    incidents = (
        IncidentDialyse.objects
        .select_related("seance")
        .order_by("-date_heure")
    )

    role_obj = (
        Fonction.objects
        .filter(userKey=request.user)
        .select_related("fonctionKey")
        .first()
    )
    fonction_key = role_obj.fonctionKey.roleName if role_obj and role_obj.fonctionKey else "Utilisateur"

    return render(
        request,
        "back-end/dialyse/incident_list.html",
        {
            "incidents": incidents,
            "fonctionKey": fonction_key,
        },
    )

# 
# ===========================================================================================================================
# MODIFICATION DES INCIDENT
# ===========================================================================================================================
@login_required
def modifier_incident_dialyse(request, incident_id):
    incident = get_object_or_404(IncidentDialyse, pk=incident_id)

    if request.method == "POST":
        form = IncidentDialyseForm(request.POST, instance=incident)
        if form.is_valid():
            incident_modifie = form.save(commit=False)
            incident_modifie.soignant = request.user.get_full_name() or request.user.username
            incident_modifie.save()
            messages.success(request, "Incident modifié avec succès.")
            return redirect("liste_incidents_dialyse")
    else:
        form = IncidentDialyseForm(instance=incident)

    role_obj = (
        Fonction.objects
        .filter(userKey=request.user)
        .select_related("fonctionKey")
        .first()
    )
    fonction_key = role_obj.fonctionKey.roleName if role_obj and role_obj.fonctionKey else "Utilisateur"

    return render(
        request,
        "back-end/dialyse/incident_modifier.html",
        {
            "form": form,
            "incident": incident,
            "fonctionKey": fonction_key,
        },
    )

#
# =================================================================================================================================
# SUPRIMER INCIDENT 
# =================================================================================================================================
@login_required
def supprimer_incident_dialyse(request, incident_id):
    incident = get_object_or_404(IncidentDialyse, pk=incident_id)

    if request.method == "POST":
        incident.delete()
        messages.success(request, "Incident supprimé avec succès.")
        return redirect("liste_incidents_dialyse")

    role_obj = (
        Fonction.objects
        .filter(userKey=request.user)
        .select_related("fonctionKey")
        .first()
    )
    fonction_key = role_obj.fonctionKey.roleName if role_obj and role_obj.fonctionKey else "Utilisateur"

    return render(
        request,
        "back-end/dialyse/incident_supprimer.html",
        {
            "incident": incident,
            "fonctionKey": fonction_key,
        },
    )


#
# ==============================================================================================================================
#  MEDECIN DIALYSE ALL
# ==============================================================================================================================
@login_required
def prescription_dialyse_medecin_detail(request, pk):
    prescription = get_object_or_404(
        PrescriptionDialyse.objects.select_related("patient", "prestation"),
        pk=pk
    )

    if request.method == "POST":
        action = request.POST.get("action")
        remarque_medecin = request.POST.get("remarque_medecin", "").strip()

        if remarque_medecin:
            old_remarques = prescription.remarques or ""
            prescription.remarques = f"{old_remarques}\n\n[Remarque médecin] {remarque_medecin}".strip()

        if action == "valider":
            prescription.statut = "VALIDEE"
            messages.success(request, "Prescription validée avec succès.")
        elif action == "rejeter":
            prescription.statut = "REJETEE"
            messages.warning(request, "Prescription rejetée.")
        else:
            messages.error(request, "Action non reconnue.")
            return redirect("prescription_dialyse_medecin_detail", pk=pk)

        prescription.save()
        return redirect("prescription_dialyse_medecin_detail", pk=pk)

    seances = (
        prescription.seances
        .all()
        .prefetch_related("incidents", "parametrages", "consommations__consommable")
        .order_by("-date_heure_debut")
    )

    incidents = IncidentDialyse.objects.filter(seance__prescription=prescription).select_related("seance")
    consommations = ConsommationSeance.objects.filter(seance__prescription=prescription).select_related("seance", "consommable", "prestation")

    role_obj = (
        Fonction.objects
        .filter(userKey=request.user)
        .select_related("fonctionKey")
        .first()
    )
    fonction_key = role_obj.fonctionKey.roleName if role_obj and role_obj.fonctionKey else "Utilisateur"

    context = {
        "fonctionKey": fonction_key,
        "prescription": prescription,
        "seances": seances,
        "incidents": incidents,
        "consommations": consommations,
        "nb_seances": seances.count(),
        "nb_seances_terminees": seances.filter(statut="TERMINEE").count(),
        "nb_seances_annulees": seances.filter(statut="ANNULEE").count(),
        "nb_incidents": incidents.count(),
        "nb_incidents_graves": incidents.filter(gravite="GRAVE").count(),
        "poids_perdu_total": seances.aggregate(total=Sum("poids_perdu_kg"))["total"] or 0,
        "titre_page": "Suivi médical de la prescription",
    }

    return render(request, "back-end/dialyse/prescription_medecin_detail.html", context)


#
# ==============================================================================================================
#  CAISSE EPARGNE 
# ===============================================================================================================
@login_required
def ajouter_epargne(request):
    """Vue pour mettre de l'argent dans la caisse d'épargne"""

    role_obj = (
            Fonction.objects
            .filter(userKey=request.user)
            .select_related("fonctionKey")
            .first()
        )
    fonction_key = role_obj.fonctionKey.roleName if role_obj and role_obj.fonctionKey else "Utilisateur"
    
    # Calcul automatique des soldes pour affichage
    solde_usd = CaisseEpargne.get_solde_disponible('USD')
    solde_cdf = CaisseEpargne.get_solde_disponible('CDF')
    
    # Récupérer les derniers paiements pour le select
    derniers_paiements = Paiement.objects.all().order_by('-date_paiement')[:50]
    
    if request.method == 'POST':
        form = CaisseEpargneForm(request.POST)
        form.instance.caissier = request.user  # Définir automatiquement le caissier
        
        if form.is_valid():
            try:
                epargne = form.save()
                messages.success(
                    request,
                    f"✅ Épargne créée avec succès !\n"
                    f"📦 {epargne.montant_epargne} {epargne.devise} épargné pour : {epargne.get_objet_display()}\n"
                    f"💰 Nouveau solde disponible : {CaisseEpargne.get_solde_disponible(epargne.devise):.2f} {epargne.devise}"
                )
                return redirect('liste_epargnes')  # ou 'dashboard_caisse'
            except Exception as e:
                messages.error(request, f"❌ Erreur : {str(e)}")
        else:
            messages.error(request, "❌ Veuillez corriger les erreurs ci-dessous.")
    else:
        form = CaisseEpargneForm()
    
    context = {
        'form': form,
        'solde_usd': solde_usd,
        'solde_cdf': solde_cdf,
        'derniers_paiements': derniers_paiements,
        'title': '💰 Mettre de l\'argent en caisse',
        'fonctionKey': fonction_key ,
    }
    
    return render(request, 'back-end/caisse/ajouter_epargne.html', context)

# ====================================================================================================================
# LISTE EPARGNE
# ====================================================================================================================
@login_required
def liste_epargnes(request):
    """Liste de toutes les épargnes"""
    epargnes = CaisseEpargne.objects.all().select_related('caissier', 'paiement').order_by('-date_epargne')
    
    # Stats par devise
    total_epargne_usd = CaisseEpargne.objects.filter(
        devise='USD', est_actif=True
    ).aggregate(total=Sum('montant_epargne'))['total'] or Decimal('0.00')
    
    total_epargne_cdf = CaisseEpargne.objects.filter(
        devise='CDF', est_actif=True
    ).aggregate(total=Sum('montant_epargne'))['total'] or Decimal('0.00')

    role_obj = (
            Fonction.objects
            .filter(userKey=request.user)
            .select_related("fonctionKey")
            .first()
        )
    fonction_key = role_obj.fonctionKey.roleName if role_obj and role_obj.fonctionKey else "Utilisateur"
    
    context = {
        'epargnes': epargnes,
        'total_epargne_usd': total_epargne_usd,
        'total_epargne_cdf': total_epargne_cdf,
        'solde_usd': CaisseEpargne.get_solde_disponible('USD'),
        'solde_cdf': CaisseEpargne.get_solde_disponible('CDF'),
        'fonctionKey' : fonction_key
    }
    
    return render(request, 'back-end/caisse/liste_epargnes.html', context)

#
# ========================================================================================================================
# DASHBOARD CAISSE
# ========================================================================================================================
@login_required
def dashboard_caisse(request):
    """Dashboard complet avec tous les soldes"""
    
    # USD
    total_entrees_usd = Paiement.objects.filter(devise='USD').aggregate(
        total=Sum('montant_verse')
    )['total'] or Decimal('0.00')
    
    total_depenses_reelles_usd = Depense.objects.filter(devise='USD').aggregate(
        total=Sum('montant')
    )['total'] or Decimal('0.00')
    
    total_epargnes_actives_usd = CaisseEpargne.objects.filter(
        devise='USD', est_actif=True
    ).aggregate(total=Sum('montant_epargne'))['total'] or Decimal('0.00')
    
    # DÉPENSE TOTALE = Dépenses réelles + Épargnes actives
    total_depenses_totale_usd = total_depenses_reelles_usd + total_epargnes_actives_usd
    
    # SOLDE DISPONIBLE = Entrées - Dépenses réelles - Épargnes actives
    solde_usd = total_entrees_usd - total_depenses_reelles_usd - total_epargnes_actives_usd
    
    # CDF
    total_entrees_cdf = Paiement.objects.filter(devise='CDF').aggregate(
        total=Sum('montant_verse')
    )['total'] or Decimal('0.00')
    
    total_depenses_reelles_cdf = Depense.objects.filter(devise='CDF').aggregate(
        total=Sum('montant')
    )['total'] or Decimal('0.00')
    
    total_epargnes_actives_cdf = CaisseEpargne.objects.filter(
        devise='CDF', est_actif=True
    ).aggregate(total=Sum('montant_epargne'))['total'] or Decimal('0.00')
    
    # DÉPENSE TOTALE = Dépenses réelles + Épargnes actives
    total_depenses_totale_cdf = total_depenses_reelles_cdf + total_epargnes_actives_cdf
    
    # SOLDE DISPONIBLE = Entrées - Dépenses réelles - Épargnes actives
    solde_cdf = total_entrees_cdf - total_depenses_reelles_cdf - total_epargnes_actives_cdf

    role_obj = (
        Fonction.objects
        .filter(userKey=request.user)
        .select_related("fonctionKey")
        .first()
    )
    fonction_key = role_obj.fonctionKey.roleName if role_obj and role_obj.fonctionKey else "Utilisateur"
    
    context = {
        # USD
        'total_entrees_usd': total_entrees_usd,
        'total_depenses_reelles_usd': total_depenses_reelles_usd,
        'total_epargnes_actives_usd': total_epargnes_actives_usd,
        'total_depenses_totale_usd': total_depenses_totale_usd,
        'solde_usd': solde_usd,
        
        # CDF
        'total_entrees_cdf': total_entrees_cdf,
        'total_depenses_reelles_cdf': total_depenses_reelles_cdf,
        'total_epargnes_actives_cdf': total_epargnes_actives_cdf,
        'total_depenses_totale_cdf': total_depenses_totale_cdf,
        'solde_cdf': solde_cdf,
        
        # Autres
        'dernieres_epargnes': CaisseEpargne.objects.all()[:10],
        'fonctionKey': fonction_key,
    }
    
    return render(request, 'back-end/caisse/dashboard_caisse.html', context)

#
# ==========================================================================================================
# DEACTIVATION  EPARGNE
# ==========================================================================================================
@login_required
def desactiver_epargne(request, pk):
    """Désactiver une épargne (libère l'argent)"""
    epargne = get_object_or_404(CaisseEpargne, pk=pk)
    epargne.est_actif = False
    epargne.save()
    
    messages.success(
        request,
        f"✅ Épargne désactivée ! {epargne.montant_epargne} {epargne.devise} remis en circulation.\n"
        f"💰 Nouveau solde : {CaisseEpargne.get_solde_disponible(epargne.devise):.2f} {epargne.devise}"
    )
    
    role_obj = (
        Fonction.objects
        .filter(userKey=request.user)
        .select_related("fonctionKey")
        .first()
    )
    fonction_key = role_obj.fonctionKey.roleName if role_obj and role_obj.fonctionKey else "Utilisateur"
    
    # ✅ CORRECTION : Utiliser reverse avec query parameters
    from django.urls import reverse
    return redirect(f"{reverse('liste_epargnes')}?fonctionKey={fonction_key}")



# ===============================================================================================================
# PAIEMENT DE LA DIALYSE LISTE FACTURATION
# ===============================================================================================================
@login_required
def impressions_paiements_dialyse(request):
    """
    Liste et impression des paiements de dialyse.
    Le reste à payer est calculé PAR PRESCRIPTION, de manière cumulative.
    """
    from collections import defaultdict
    role_obj = Fonction.objects.filter(userKey=request.user).first()
    fonction_key = role_obj.fonctionKey.roleName if role_obj and role_obj.fonctionKey else "Utilisateur"

    # Filtres
    date_debut = request.GET.get("date_debut", "")
    date_fin = request.GET.get("date_fin", "")
    prescription_id = request.GET.get("prescription", "")
    patient_nom = request.GET.get("patient", "").strip()
    caissier = request.GET.get("caissier", "").strip()

    # Base queryset : uniquement les paiements de dialyse
    paiements_qs = (
        Paiement.objects.filter(service="DIALYSE")
        .select_related(
            "prescription_dialyse",
            "prescription_dialyse__patient",
            "prescription_dialyse__prestation",
            "caissier",
        )
    )

    # Filtres de dates
    if date_debut:
        try:
            dt_debut = datetime.strptime(date_debut, "%Y-%m-%d").date()
            paiements_qs = paiements_qs.filter(date_paiement__date__gte=dt_debut)
        except (ValueError, TypeError):
            pass

    if date_fin:
        try:
            dt_fin = datetime.strptime(date_fin, "%Y-%m-%d").date()
            paiements_qs = paiements_qs.filter(date_paiement__date__lte=dt_fin)
        except (ValueError, TypeError):
            pass

    # Filtre par prescription
    if prescription_id:
        paiements_qs = paiements_qs.filter(prescription_dialyse_id=prescription_id)

    # Filtre par patient (nom)
    if patient_nom:
        paiements_qs = paiements_qs.filter(
            Q(prescription_dialyse__patient__noms__icontains=patient_nom) |
            Q(prescription_dialyse__nom_patient_externe__icontains=patient_nom)
        )

    # Filtre par caissier
    if caissier:
        paiements_qs = paiements_qs.filter(
            Q(caissier__username__icontains=caissier) |
            Q(caissier__first_name__icontains=caissier) |
            Q(caissier__last_name__icontains=caissier)
        )

    # On trie pour le calcul cumulatif (par prescription, puis par date/id croissants)
    paiements_qs = paiements_qs.order_by("prescription_dialyse_id", "date_paiement", "id")

    # Totaux généraux (pour le pied du tableau)
    total_verse = paiements_qs.aggregate(total=Sum("montant_verse"))["total"] or Decimal("0.00")
    total_reduction = paiements_qs.aggregate(total=Sum("montant_reduction"))["total"] or Decimal("0.00")

    # ---- CALCUL DU RESTE À PAYER PAR PRESCRIPTION (cumulatif) ----
    groupes = defaultdict(list)
    for p in paiements_qs:
        groupes[p.prescription_dialyse_id].append(p)

    paiements_list = []

    for presc_id, items in groupes.items():
        prescription = items[0].prescription_dialyse
        montant_total = prescription.montant_total or Decimal("0.00")

        cumul_verse = Decimal("0.00")
        cumul_reduction = Decimal("0.00")

        for p in items:
            cumul_verse += p.montant_verse or Decimal("0.00")
            cumul_reduction += p.montant_reduction or Decimal("0.00")

            reste = max(
                Decimal("0.00"),
                montant_total - cumul_verse - cumul_reduction
            )

            paiements_list.append({
                "paiement": p,
                "reste_a_payer_calcule": reste,
            })

    # Pour l’affichage on veut les plus récents en haut
    paiements_list.sort(key=lambda x: x["paiement"].date_paiement, reverse=True)

    # Récapitulatif d’une prescription précise (en haut, les trois boxes)
    reste_a_payer_global = None
    montant_total_prescription = None

    if prescription_id:
        try:
            prescription = PrescriptionDialyse.objects.get(pk=prescription_id)
            montant_total_prescription = prescription.montant_total

            total_paye_presc = Paiement.objects.filter(
                prescription_dialyse=prescription,
                service="DIALYSE",
            ).aggregate(
                total_verse=Sum("montant_verse"),
                total_reduction=Sum("montant_reduction"),
            )
            t_verse = total_paye_presc["total_verse"] or Decimal("0.00")
            t_reduc = total_paye_presc["total_reduction"] or Decimal("0.00")

            reste_a_payer_global = max(
                Decimal("0.00"),
                montant_total_prescription - t_verse - t_reduc
            )
        except PrescriptionDialyse.DoesNotExist:
            pass

    context = {
        "paiements_list": paiements_list,
        "fonctionKey": fonction_key,
        "date_debut": date_debut,
        "date_fin": date_fin,
        "prescription_id": prescription_id,
        "patient_nom": patient_nom,
        "caissier": caissier,
        "total_verse": total_verse,
        "total_reduction": total_reduction,
        "today": timezone.now().date(),
        "reste_a_payer_global": reste_a_payer_global,
        "montant_total_prescription": montant_total_prescription,
    }

    if request.GET.get("print") == "1":
        return render(request, "back-end/dialyse/impressions_paiements_dialyse_print.html", context)

    return render(request, "back-end/dialyse/impressions_paiements_dialyse.html", context)
# =====================================================================================================================
# IMPRIMER DIALYSE
# =====================================================================================================================
@login_required
def impression_paiement_dialyse_detail(request, pk):
    """
    Impression d'un paiement unique de dialyse (reçu).
    Affiche le net payé pour CE paiement et le reste à payer GLOBAL de la prescription.
    """
    paiement = get_object_or_404(
        Paiement.objects.select_related(
            "prescription_dialyse",
            "prescription_dialyse__patient",
            "prescription_dialyse__prestation",
            "caissier",
        ),
        pk=pk,
        service="DIALYSE",
    )

    # Rôle de l'utilisateur connecté (si tu l’affiches dans le template)
    role_obj = Fonction.objects.filter(userKey=request.user).first()
    fonction_key = role_obj.fonctionKey.roleName if role_obj and role_obj.fonctionKey else "Utilisateur"

    # Net payé pour CE paiement
    net_paye = (paiement.montant_verse or Decimal("0.00")) - (paiement.montant_reduction or Decimal("0.00"))

    # Prescription liée
    prescription = paiement.prescription_dialyse

    if prescription and prescription.montant_total is not None:
        montant_total = prescription.montant_total
    else:
        montant_total = Decimal("0.00")

    # Total payé (tous les paiements) pour cette prescription
    total_paiements = Paiement.objects.filter(
        prescription_dialyse=prescription,
        service="DIALYSE",
    ).aggregate(
        total_verse=Sum("montant_verse"),
        total_reduction=Sum("montant_reduction"),
    )

    total_verse = total_paiements["total_verse"] or Decimal("0.00")
    total_reduction = total_paiements["total_reduction"] or Decimal("0.00")

    # Reste à payer GLOBAL de la prescription
    reste_a_payer = max(
        Decimal("0.00"),
        montant_total - total_verse - total_reduction
    )

    context = {
        "paiement": paiement,
        "fonctionKey": fonction_key,
        "net_paye": net_paye,
        "reste_a_payer": reste_a_payer,
        "today": timezone.now().date(),
    }

    return render(request, "back-end/dialyse/impression_paiement_dialyse_recu.html", context)



#
#
# ------------------------------------------------------------------------------------------------------
# ------------------------------------------------------------------------------------------------------
# le 20 mise en jour 
# le 22/10/2025
# ==========================================================
# AIDE : LE ROLE PEUT-IL GERER LES RENDEZ-VOUS ?
# ----------------------------------------------------------
# Seuls les médecins et les administrateurs sont autorisés.
# ==========================================================

# ==========================================================
# AIDE : LE ROLE PEUT-IL GERER LES RENDEZ-VOUS ?
# ----------------------------------------------------------
# Seuls les médecins et les administrateurs sont autorisés.
# (Garde une seule copie de cette fonction dans views.py)
# ==========================================================

def _role_medecin(request):

  role_obj = Fonction.objects.filter(
    userKey=request.user
  ).first()

  fonctionKey = (
    role_obj.fonctionKey.roleName
    if role_obj and role_obj.fonctionKey
    else None
  )

  nom_role = (fonctionKey or '').lower()

  mots_autorises = ['medecin', 'médecin', 'docteur', 'admin','receptionniste','receptionniste']

  autorise = any(
    mot in nom_role
    for mot in mots_autorises
  )

  return autorise, fonctionKey


# ==========================================================
# DONNER UN RENDEZ-VOUS A UN PATIENT
# ==========================================================

@login_required
def donner_rendez_vous(request, patient_id):

  # ------------------------------------------------
  # 1. Vérification du rôle
  # ------------------------------------------------
  autorise, fonctionKey = _role_medecin(request)

  if not autorise:

    messages.error(
      request,
      "Seul un médecin peut donner un rendez-vous."
    )

    return redirect('dashboard')

  # ------------------------------------------------
  # 2. Patient et dernière consultation
  # ------------------------------------------------
  patient = get_object_or_404(
    Patient,
    id=patient_id
  )

  # La dernière consultation du patient (si elle existe)
  consultation = (
    Consultation.objects
    .filter(triage__patient=patient)
    .order_by('-date_creation')
    .first()
  )

  # ------------------------------------------------
  # 3. Rendez-vous déjà planifiés pour ce patient
  #    CORRECTION : on compare avec la DATE du jour
  # ------------------------------------------------
  rdv_existants = (
    RendezVousDocteur.objects
    .filter(
      patient=patient,
      statut='PLANIFIE',
      date_rdv__gte=date_du_jour()
    )
    .select_related('medecin')
    .order_by('date_rdv', 'heure_rdv')
  )

  # ------------------------------------------------
  # 4. Enregistrement du rendez-vous
  # ------------------------------------------------
  if request.method == 'POST':

    form = RendezVousDocteurForm(
      request.POST,
      medecin=request.user,
      patient=patient,
      consultation=consultation
    )

    if form.is_valid():

      form.save()

      messages.success(
        request,
        f"Rendez-vous enregistré pour {patient.noms}."
      )

      return redirect('mes_rendez_vous')

    else:

      messages.error(
        request,
        "Veuillez vérifier les erreurs du formulaire."
      )

  else:

    form = RendezVousDocteurForm(
      medecin=request.user,
      patient=patient,
      consultation=consultation
    )

  # ------------------------------------------------
  # 5. Affichage
  # ------------------------------------------------
  context = {
    'form': form,
    'patient': patient,
    'consultation': consultation,
    'rdv_existants': rdv_existants,
    'fonctionKey': fonctionKey,
  }

  return render(
    request,
    'back-end/medecin/donner_rendez_vous.html',
    context
  )


# ==========================================================
# LISTE DES RENDEZ-VOUS DU MEDECIN
# ==========================================================

@login_required
def mes_rendez_vous(request):

  # ------------------------------------------------
  # 1. Vérification du rôle
  # ------------------------------------------------
  autorise, fonctionKey = _role_medecin(request)

  if not autorise:

    messages.error(
      request,
      "Vous n'avez pas accès aux rendez-vous."
    )

    return redirect('dashboard')

  # ------------------------------------------------
  # 2. Rendez-vous : le médecin voit les siens,
  #    l'administrateur voit tous les rendez-vous
  # ------------------------------------------------
  rendez_vous = RendezVousDocteur.objects.select_related(
    'patient',
    'medecin'
  )

  if 'admin' and 'receptionniste' not in (fonctionKey or '').lower():
    rendez_vous = rendez_vous.filter(
      medecin=request.user
    ) 
    
    

  # ------------------------------------------------
  # 3. Filtre par statut (facultatif)
  # ------------------------------------------------
  statut_filtre = request.GET.get('statut', '')

  statuts_valides = [
    code for code, nom in RendezVousDocteur.STATUT_CHOICES
  ]

  if statut_filtre in statuts_valides:
    rendez_vous = rendez_vous.filter(
      statut=statut_filtre
    )

  # ------------------------------------------------
  # 4. Recherche par nom ou code du patient
  # ------------------------------------------------
  query = request.GET.get('q', '').strip()

  if query:
    rendez_vous = rendez_vous.filter(
      Q(patient__noms__icontains=query)
      | Q(patient__code_patient__icontains=query)
    )

  # ------------------------------------------------
  # 5. Les plus proches en premier
  # ------------------------------------------------
  rendez_vous = rendez_vous.order_by(
    'date_rdv',
    'heure_rdv'
  )

  # ------------------------------------------------
  # 6. Affichage
  #    CORRECTION : date du jour (et non localtime)
  # ------------------------------------------------
  context = {
    'rendez_vous': rendez_vous,
    'statut_filtre': statut_filtre,
    'statuts': RendezVousDocteur.STATUT_CHOICES,
    'query': query,
    'aujourdhui': date_du_jour(),
    'fonctionKey': fonctionKey,
  }

  return render(
    request,
    'back-end/medecin/mes_rendez_vous.html',
    context
  )


# ==========================================================
# CHANGER LE STATUT D'UN RENDEZ-VOUS
# (honoré, manqué, annulé)
# ==========================================================

@login_required
def changer_statut_rendez_vous(request, rdv_id):

  # ------------------------------------------------
  # 1. Vérification du rôle
  # ------------------------------------------------
  autorise, fonctionKey = _role_medecin(request)

  if not autorise:

    messages.error(
      request,
      "Vous n'avez pas accès aux rendez-vous."
    )

    return redirect('dashboard')

  rdv = get_object_or_404(
    RendezVousDocteur,
    id=rdv_id
  )

  # ------------------------------------------------
  # 2. Seul le médecin du rendez-vous (ou un admin)
  #    peut changer son statut
  # ------------------------------------------------
  est_admin = 'admin' in (fonctionKey or '').lower()

  if rdv.medecin_id != request.user.id and not est_admin:

    messages.error(
      request,
      "Ce rendez-vous appartient à un autre médecin."
    )

    return redirect('mes_rendez_vous')

  # ------------------------------------------------
  # 3. Enregistrement du nouveau statut
  # ------------------------------------------------
  if request.method == 'POST':

    form = RendezVousStatutForm(
      request.POST,
      instance=rdv
    )

    if form.is_valid():

      form.save()

      messages.success(
        request,
        "Le statut du rendez-vous a été mis à jour."
      )

    else:

      messages.error(
        request,
        "Impossible de changer le statut."
      )

  return redirect('mes_rendez_vous')



