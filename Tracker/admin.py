from django.contrib import admin
from django.contrib.auth.admin import GroupAdmin, UserAdmin
from django.contrib.auth.models import Group, User

from .models import (
    Agent,
    Destination,
    Manager,
    Notification,
    Réclamation,
    suivi_journalier,
    étudiant,
)


class SuperuserAdminSite(admin.AdminSite):
    site_header = "Service Rétention — AdministratRéion"
    site_title = "Administration"
    index_title = "Gestion du service"

    def has_permission(self, request):
        return request.user.is_active and request.user.is_superuser or request.user.is_active and request.user.is_staff


class SuiviJournalierInline(admin.TabularInline):
    model = suivi_journalier
    extra = 0
    readonly_fields = ("date", "created_by")


class ManagerAdmin(admin.ModelAdmin):
    list_display = ("first_name", "last_name", "username", "email_professionel", "Numéro_Téléphone")
    search_fields = ("first_name", "last_name", "email_professionel", "Numéro_Téléphone", "username__username")
    list_filter = ('Destination',)
    list_per_page = 25


class AgentAdmin(admin.ModelAdmin):
    list_display = (
        "first_name",
        "last_name",
        "username",
        "is_team_leader",
        "email_professionel",
        "Numéro_Téléphone",
    )
    list_filter = ("is_team_leader",)
    search_fields = ("first_name", "last_name", "email_professionel", "Numéro_Téléphone", "username__username")
    list_per_page = 25


class DestinationAdmin(admin.ModelAdmin):
    list_display = ("name", )
    search_fields = ("name", "description")
    list_per_page = 25


class EtudiantAdmin(admin.ModelAdmin):
    list_display = (
        "first_name",
        "last_name",
        "service_id",
        "email",
        "Numéro_Téléphone",
        "destination",
    )
    list_filter = ("destination",)
    search_fields = ("first_name", "last_name", "email", "Numéro_Téléphone", "destination__name")
    list_per_page = 25


class ReclamationAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "type_de_probléme",
        "status",
        "étudiant",
        "agent",
        "created_at",
    )
    list_filter = ("type_de_probléme", "status", "agent", "étudiant__destination")
    search_fields = (
        "title",
        "Probléme",
        "type_de_probléme",
        "Solution_proposée",
        "étudiant__first_name",
        "étudiant__last_name",
        "agent__first_name",
        "agent__last_name",
    )
    inlines = (SuiviJournalierInline,)
    readonly_fields = ("created_at",)
    list_per_page = 25

    def save_model(self, request, obj, form, change):
        if not change and obj.created_by_id is None:
            obj.created_by = request.user
        if not change or "agent" in form.changed_data:
            obj.assigned_by = request.user
        super().save_model(request, obj, form, change)


class SuiviJournalierAdmin(admin.ModelAdmin):
    list_display = ("réclamation", "type_de_contact", "status", "date", "created_by")
    list_filter = ("type_de_contact", "status", "date")
    search_fields = ("réclamation__title", "description", "created_by__username")
    readonly_fields = ("date", "created_by")
    list_per_page = 25


class NotificationAdmin(admin.ModelAdmin):
    list_display = ("recipient", "reclamation", "created_at", "read_at")
    list_filter = ("read_at", "created_at")
    search_fields = ("recipient__username", "reclamation__title", "message")
    readonly_fields = ("created_at",)
    list_per_page = 25


secure_admin_site = SuperuserAdminSite(name="admin")
secure_admin_site.register(User, UserAdmin)
secure_admin_site.register(Group, GroupAdmin)
secure_admin_site.register(Manager, ManagerAdmin)
secure_admin_site.register(Agent, AgentAdmin)
secure_admin_site.register(Destination, DestinationAdmin)
secure_admin_site.register(étudiant, EtudiantAdmin)
secure_admin_site.register(Réclamation, ReclamationAdmin)
secure_admin_site.register(suivi_journalier, SuiviJournalierAdmin)
secure_admin_site.register(Notification, NotificationAdmin)
