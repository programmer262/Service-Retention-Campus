from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
# Create your models here.
import uuid
class Agent(models.Model):
    username = models.OneToOneField('auth.User', on_delete=models.CASCADE)
    first_name = models.CharField(max_length=200,verbose_name='First Name')
    last_name = models.CharField(max_length=200,verbose_name='Last Name')
    email_professionel=models.EmailField(max_length=200,verbose_name='Email Professionel')
    Numéro_Téléphone=models.CharField(max_length=200,verbose_name='Numéro Téléphone')
    is_team_leader = models.BooleanField(default=False, verbose_name='Team leader')
    
    def __str__(self):
        return f"{self.first_name} {self.last_name}"
class Destination(models.Model):
    name=models.CharField(max_length=200,verbose_name='Destination')
    description=models.TextField(verbose_name='Description')

    def __str__(self):
        return self.name

class étudiant(models.Model):
    first_name = models.CharField(max_length=200,verbose_name='First Name')
    last_name = models.CharField(max_length=200,verbose_name='Last Name')
    email=models.EmailField(max_length=200,verbose_name='Email')
    Numéro_Téléphone=models.CharField(max_length=200,verbose_name='Numéro Téléphone')
    destination=models.ForeignKey(Destination,on_delete=models.CASCADE,verbose_name='Destination')
    service_id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True, verbose_name='Service ID')
    def __str__(self):
        return self.first_name + ' ' + self.last_name


class Réclamation(models.Model):
    STATUS_CHOICES = (
        ('En cours', 'En cours'),
        ('Résolu', 'Résolu'),
        )
    Type_choices = (
        ('Problème Agent', 'Problème Agent'),
        ('Remboursement des frais d\'écoles', 'Remboursement des frais d\'écoles'),
        ('Problème de RDV', 'Problème de RDV'),
        ('Rembourseement de frais de bureau', 'Rembourseement de frais de bureau'),
        ('Problème de visa', 'Problème de visa'),
        ('Problème de logement', 'Problème de logement'),
        ('Autre', 'Autre'),
    )
    title = models.CharField(max_length=200,verbose_name='Title')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='En cours',verbose_name='Status')
    étudiant = models.ForeignKey(étudiant, on_delete=models.PROTECT,verbose_name='Étudiant')
    agent = models.ForeignKey(Agent, on_delete=models.SET_NULL, null=True, blank=True,verbose_name='Agent')
    Probléme = models.TextField(verbose_name='Probléme')
    type_de_probléme= models.CharField(max_length=200, choices=Type_choices, default='Autre',verbose_name='Type de probléme')
    Solution_proposée = models.TextField(verbose_name='Solution proposée', blank=True, null=True)
    created_at = models.DateTimeField(
        default=timezone.now,
        editable=False,
        verbose_name='Date de création',
    )
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reclamations_created',
        verbose_name='Créé par',
    )
    assigned_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reclamations_assigned',
        verbose_name='Dernière attribution effectuée par',
    )

    def __str__(self):
        return self.title

class suivi_journalier(models.Model):
    type_de_contact_choices = (
        ('Appel téléphonique', 'Appel téléphonique'),
        ('Email', 'Email'),
        ('Réunion en personne', 'Réunion en personne'),
        ('Whatsapp', 'Whatsapp'),
        ('Autre', 'Autre'),
    )
    réclamation = models.ForeignKey(Réclamation, on_delete=models.CASCADE,verbose_name='Réclamation')
    type_de_contact = models.CharField(max_length=200,verbose_name='Type de contact',choices=type_de_contact_choices)
    date = models.DateField(auto_now_add=True,verbose_name='Date')
    created_at = models.DateTimeField(
        default=timezone.now,
        editable=False,
        verbose_name='Date et heure de l’interaction',
    )
    description = models.TextField(verbose_name='Description')
    status = models.CharField(
        max_length=20,
        choices=Réclamation.STATUS_CHOICES,
        default='En cours',
        verbose_name='Statut après interaction',
    )
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='suivis_journaliers',
        verbose_name='Enregistré par',
    )

    def __str__(self):
        return f"Suivi du {self.date} pour la réclamation: {self.réclamation.title}"


class Notification(models.Model):
    recipient = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="tracker_notifications",
        verbose_name="Destinataire",
    )
    reclamation = models.ForeignKey(
        Réclamation,
        on_delete=models.CASCADE,
        related_name="notifications",
        verbose_name="Réclamation",
    )
    message = models.CharField(max_length=300, verbose_name="Message")
    created_at = models.DateTimeField(
        default=timezone.now,
        editable=False,
        verbose_name="Date de création",
    )
    read_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Date de lecture",
    )

    class Meta:
        ordering = ("-created_at", "-pk")
        verbose_name = "Notification"
        verbose_name_plural = "Notifications"

    def __str__(self):
        return self.message


class Manager(models.Model):
    username = models.OneToOneField('auth.User', on_delete=models.CASCADE)
    first_name = models.CharField(max_length=200,verbose_name='First Name')
    last_name = models.CharField(max_length=200,verbose_name='Last Name')
    email_professionel=models.EmailField(max_length=200,verbose_name='Email Professionel')
    Numéro_Téléphone=models.CharField(max_length=200,verbose_name='Numéro Téléphone')
    Destination=models.ManyToManyField(Destination,verbose_name='Destination')