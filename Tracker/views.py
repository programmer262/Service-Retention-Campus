import csv

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models.deletion import ProtectedError
from django.db.models import Count
from django.db.models import Count, Max, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .forms import (
    InteractionForm,
    ReclamationAssignmentForm,
    ReclamationCreateForm,
    StudentForm,
)
from .models import (
    Agent,
    Destination,
    Manager,
    Notification,
    Réclamation,
    suivi_journalier,
    étudiant,
)


def _user_role(user):
    if user.is_superuser:
        return "superuser", None

    agent = Agent.objects.filter(username=user).first()
    if agent and agent.is_team_leader:
        return "team_leader", agent

    manager = Manager.objects.filter(username=user).first()
    if manager:
        return "manager", manager

    if agent:
        return "agent", agent

    raise PermissionDenied("Your account is not assigned a tracker role.")


def _managed_destinations(user, manager):
    return manager.Destination.all()


def _visible_reclamations(user, role, profile):
    reclamations = Réclamation.objects.select_related(
        "étudiant__destination", "agent", "agent__username"
    )
    if role in ("superuser", "team_leader"):
        return reclamations
    if role == "manager":
        return reclamations.filter(
            étudiant__destination__in=_managed_destinations(user, profile)
        )
    return reclamations.filter(agent=profile)


def _destination_filter(request, role, profile):
    if role == "manager":
        destinations = profile.Destination.all().order_by("name")
    elif role == "superuser":
        destinations = Destination.objects.order_by("name")
    else:
        return Destination.objects.none(), None

    selected_id = request.GET.get("destination", "").strip()
    selected_destination = None
    if selected_id:
        try:
            selected_destination = destinations.get(pk=int(selected_id))
        except (ValueError, Destination.DoesNotExist):
            from django.http import Http404

            raise Http404("Destination not found.")
    return destinations, selected_destination


def _filter_by_destination(reclamations, destination):
    if destination is not None:
        return reclamations.filter(étudiant__destination=destination)
    return reclamations


def _manageable_students(role, profile):
    students = étudiant.objects.select_related("destination")
    if role == "manager":
        return students.filter(destination__in=profile.Destination.all())
    return students


def _student_destinations(role, profile):
    if role == "manager":
        return profile.Destination.all()
    return Destination.objects.all()


def _spreadsheet_cell(value):
    value = "" if value is None else str(value)
    if value.lstrip().startswith(("=", "+", "-", "@")):
        return f"'{value}"
    return value


@login_required
def dashboard(request):
    role, profile = _user_role(request.user)
    destinations, selected_destination = _destination_filter(request, role, profile)
    reclamations = _filter_by_destination(
        _visible_reclamations(request.user, role, profile),
        selected_destination,
    )
    destination_ids = reclamations.values("étudiant__destination_id").distinct()
    if selected_destination is not None:
        student_count = étudiant.objects.filter(
            destination=selected_destination
        ).count()
        destination_count = 1
    elif role == "manager":
        student_count = étudiant.objects.filter(
            destination__in=destinations
        ).distinct().count()
        destination_count = destinations.count()
    elif role == "superuser":
        student_count = étudiant.objects.count()
        destination_count = destinations.count()
    else:
        student_count = reclamations.values("étudiant_id").distinct().count()
        destination_count = destination_ids.count()
    stats = {
        "student_count": student_count,
        "destination_count": destination_count,
        "open_count": reclamations.filter(status="En cours").count(),
        "resolved_count": reclamations.filter(status="Résolu").count(),
        "closed_count": reclamations.filter(status="Fermé").count(),
    }
    recent_reclamations = (
        reclamations.annotate(last_update=Max("suivi_journalier__date"))
        .order_by("-last_update", "-created_at", "-pk")[:8]
    )
    agent_summaries = []
    recent_actions = []
    if role in ("manager", "superuser"):
        managed_cases = _filter_by_destination(
            _visible_reclamations(request.user, role, profile),
            selected_destination,
        )
        summaries = {
            entry["agent_id"]: entry
            for entry in managed_cases.exclude(agent__isnull=True)
            .values("agent_id")
            .annotate(
                case_count=Count("pk", distinct=True),
                open_count=Count("pk", filter=Q(status="En cours"), distinct=True),
                last_update=Max("suivi_journalier__date"),
            )
        }
        agent_summaries = [
            {
                "agent": agent,
                **summaries.get(
                    agent.pk,
                    {"case_count": 0, "open_count": 0, "last_update": None},
                ),
            }
            for agent in Agent.objects.filter(
                pk__in=managed_cases.exclude(agent__isnull=True).values("agent_id")
            ).select_related("username").order_by("last_name", "first_name")
        ]
        interactions = (
            suivi_journalier.objects.filter(réclamation__in=managed_cases)
            .select_related("created_by", "réclamation", "réclamation__étudiant")
            .order_by("-created_at", "-pk")[:10]
        )
        created_cases = (
            managed_cases.filter(created_by__isnull=False)
            .select_related("created_by", "agent", "étudiant")
            .order_by("-created_at", "-pk")[:10]
        )
        recent_actions = [
            {
                "timestamp": interaction.created_at,
                "actor": interaction.created_by,
                "reclamation": interaction.réclamation,
                "kind": "interaction",
                "label": interaction.get_type_de_contact_display(),
                "status": interaction.status,
                "description": interaction.description,
            }
            for interaction in interactions
        ]
        recent_actions.extend(
            {
                "timestamp": reclamation.created_at,
                "actor": reclamation.created_by,
                "reclamation": reclamation,
                "kind": "assignment",
                "label": "Dossier créé et attribué",
                "status": reclamation.status,
                "description": (
                    f"{reclamation.étudiant.first_name} {reclamation.étudiant.last_name}"
                    + (
                        f" · Agent : {reclamation.agent.first_name} {reclamation.agent.last_name}"
                        if reclamation.agent_id
                        else ""
                    )
                ),
            }
            for reclamation in created_cases
        )
        recent_actions.sort(key=lambda action: action["timestamp"], reverse=True)
        recent_actions = recent_actions[:10]

    return render(
        request,
        "Tracker/dashboard.html",
        {
            "role": role,
            "profile": profile,
            "stats": stats,
            "recent_reclamations": recent_reclamations,
            "agent_summaries": agent_summaries,
            "recent_actions": recent_actions,
            "destinations": destinations,
            "selected_destination": selected_destination,
        },
    )


@login_required
def reclamation_list(request):
    role, profile = _user_role(request.user)
    destinations, selected_destination = _destination_filter(request, role, profile)
    reclamations = _filter_by_destination(
        _visible_reclamations(request.user, role, profile),
        selected_destination,
    )
    status = request.GET.get("status")
    if status in dict(Réclamation.STATUS_CHOICES):
        reclamations = reclamations.filter(status=status)
    problem_type = request.GET.get("type")
    if problem_type in dict(Réclamation.Type_choices):
        reclamations = reclamations.filter(type_de_probléme=problem_type)
    query = request.GET.get("q", "").strip()
    if query:
        reclamations = reclamations.filter(
            Q(title__icontains=query)
            | Q(étudiant__first_name__icontains=query)
            | Q(étudiant__last_name__icontains=query)
            | Q(agent__first_name__icontains=query)
            | Q(agent__last_name__icontains=query)
        )
    reclamations = reclamations.annotate(
        last_update=Max("suivi_journalier__date"),
        interaction_count=Count("suivi_journalier", distinct=True),
    ).order_by("-last_update", "-created_at", "-pk")
    if request.GET.get("export") == "csv":
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="reclamations.csv"'
        response.write("\ufeff")
        writer = csv.writer(response, delimiter=";", lineterminator="\r\n")
        writer.writerow(
            (
                "Agent",
                "Nom de l'étudiant",
                "Prénom de l'étudiant",
                "Numéro de téléphone",
                "Date de réclamation",
                "La réclamation",
                "Destination",
                "Solution proposée",
                "Status",
            )
        )
        for reclamation in reclamations:
            agent_name = (
                f"{reclamation.agent.first_name} {reclamation.agent.last_name}"
                if reclamation.agent_id
                else "Non assigné"
            )
            writer.writerow(
                _spreadsheet_cell(value)
                for value in (
                    agent_name,
                    reclamation.étudiant.last_name,
                    reclamation.étudiant.first_name,
                    reclamation.étudiant.Numéro_Téléphone,
                    timezone.localtime(reclamation.created_at).strftime("%d/%m/%Y"),
                    f"{reclamation.title}\n{reclamation.Probléme}",
                    reclamation.étudiant.destination.name,
                    reclamation.Solution_proposée,
                    reclamation.status,
                )
            )
        return response

    return render(
        request,
        "Tracker/reclamation_list.html",
        {
            "role": role,
            "reclamations": reclamations,
            "selected_status": status or "",
            "selected_type": problem_type or "",
            "query": query,
            "status_choices": Réclamation.STATUS_CHOICES,
            "type_choices": Réclamation.Type_choices,
            "destinations": destinations,
            "selected_destination": selected_destination,
        },
    )


@login_required
def reclamation_detail(request, pk):
    role, profile = _user_role(request.user)
    reclamation = get_object_or_404(
        _visible_reclamations(request.user, role, profile), pk=pk
    )
    interaction_form = None
    can_log_interaction = role == "superuser" or bool(
        reclamation.agent_id and reclamation.agent.username_id == request.user.pk
    )
    if request.method == "POST":
        if not can_log_interaction:
            raise PermissionDenied(
                "Only the assigned agent or a superuser can update this case."
            )
        interaction_form = InteractionForm(request.POST)
        if interaction_form.is_valid():
            with transaction.atomic():
                locked_reclamation = Réclamation.objects.select_for_update().get(
                    pk=reclamation.pk
                )
                interaction = interaction_form.save(commit=False)
                interaction.réclamation = locked_reclamation
                interaction.created_by = request.user
                locked_reclamation.status = interaction.status
                locked_reclamation.save(update_fields=("status",))
                interaction.save()
            return redirect("reclamation-detail", pk=reclamation.pk)
    else:
        interaction_form = InteractionForm(initial={"status": reclamation.status})
    interactions = reclamation.suivi_journalier_set.select_related("created_by").order_by(
        "-date", "-pk"
    )
    can_assign_agent = role in ("manager", "team_leader", "superuser")
    return render(
        request,
        "Tracker/reclamation_detail.html",
        {
            "role": role,
            "reclamation": reclamation,
            "interactions": interactions,
            "interaction_form": interaction_form,
            "can_log_interaction": can_log_interaction,
            "assignment_form": ReclamationAssignmentForm(instance=reclamation)
            if can_assign_agent
            else None,
            "can_assign_agent": can_assign_agent,
        },
    )


@login_required
def reclamation_assign_agent(request, pk):
    if request.method != "POST":
        raise PermissionDenied("Agent assignments can only be changed with POST.")
    role, _profile = _user_role(request.user)
    if role not in ("manager", "team_leader", "superuser"):
        raise PermissionDenied(
            "Only managers, team leaders, or superusers can reassign cases."
        )

    reclamation = get_object_or_404(
        _visible_reclamations(request.user, role, _profile),
        pk=pk,
    )
    form = ReclamationAssignmentForm(request.POST, instance=reclamation)
    if form.is_valid():
        updated_reclamation = form.save(commit=False)
        updated_reclamation.assigned_by = request.user
        updated_reclamation.save(update_fields=("agent", "assigned_by"))
        return redirect("reclamation-detail", pk=reclamation.pk)

    role, _profile = _user_role(request.user)
    can_log_interaction = role == "superuser" or bool(
        reclamation.agent_id and reclamation.agent.username_id == request.user.pk
    )
    return render(
        request,
        "Tracker/reclamation_detail.html",
        {
            "role": role,
            "reclamation": reclamation,
            "interactions": reclamation.suivi_journalier_set.select_related(
                "created_by"
            ).order_by("-created_at", "-pk"),
            "interaction_form": InteractionForm(
                initial={"status": reclamation.status}
            )
            if can_log_interaction
            else None,
            "can_log_interaction": can_log_interaction,
            "assignment_form": form,
            "can_assign_agent": True,
        },
    )


@login_required
def reclamation_create(request):
    role, _profile = _user_role(request.user)
    if role not in ("team_leader", "superuser"):
        raise PermissionDenied(
            "Only team leaders or superusers can create and assign cases."
        )

    form = ReclamationCreateForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        reclamation = form.save(commit=False)
        reclamation.created_by = request.user
        reclamation.assigned_by = request.user
        reclamation.save()
        return redirect("reclamation-detail", pk=reclamation.pk)
    return render(
        request,
        "Tracker/reclamation_form.html",
        {"role": role, "form": form},
    )


@login_required
def student_list(request):
    role, profile = _user_role(request.user)
    if role not in ("manager", "team_leader", "superuser"):
        raise PermissionDenied(
            "Only managers, team leaders, or superusers can manage students."
        )

    students = _manageable_students(role, profile).annotate(
        case_count=Count("réclamation")
    )
    query = request.GET.get("q", "").strip()
    if query:
        students = students.filter(
            Q(first_name__icontains=query)
            | Q(last_name__icontains=query)
            | Q(email__icontains=query)
            | Q(Numéro_Téléphone__icontains=query)
            | Q(service_id__icontains=query)
        )
    return render(
        request,
        "Tracker/student_list.html",
        {
            "role": role,
            "students": students.order_by("last_name", "first_name", "pk"),
            "query": query,
        },
    )


@login_required
def student_create(request):
    role, profile = _user_role(request.user)
    if role not in ("manager", "team_leader", "superuser"):
        raise PermissionDenied(
            "Only managers, team leaders, or superusers can manage students."
        )

    destinations = _student_destinations(role, profile)
    form = StudentForm(
        request.POST or None,
        destinations=destinations,
    )
    if request.method == "POST" and form.is_valid():
        student = form.save()
        return redirect("student-list")
    return render(
        request,
        "Tracker/student_form.html",
        {"role": role, "form": form, "is_create": True},
    )


@login_required
def student_update(request, pk):
    role, profile = _user_role(request.user)
    if role not in ("manager", "team_leader", "superuser"):
        raise PermissionDenied(
            "Only managers, team leaders, or superusers can manage students."
        )

    student = get_object_or_404(_manageable_students(role, profile), pk=pk)
    form = StudentForm(
        request.POST or None,
        instance=student,
        destinations=_student_destinations(role, profile),
    )
    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("student-list")
    return render(
        request,
        "Tracker/student_form.html",
        {"role": role, "form": form, "student": student, "is_create": False},
    )


@login_required
def student_delete(request, pk):
    if request.method not in ("GET", "POST"):
        raise PermissionDenied("Students can only be deleted with GET or POST.")
    role, profile = _user_role(request.user)
    if role not in ("manager", "team_leader", "superuser"):
        raise PermissionDenied(
            "Only managers, team leaders, or superusers can manage students."
        )

    student = get_object_or_404(_manageable_students(role, profile), pk=pk)
    if Réclamation.objects.filter(étudiant=student).exists():
        return render(
            request,
            "Tracker/student_delete.html",
            {
                "role": role,
                "student": student,
                "case_count": Réclamation.objects.filter(étudiant=student).count(),
                "deletion_blocked": True,
            },
            status=400 if request.method == "POST" else 200,
        )

    if request.method == "POST":
        try:
            student.delete()
        except ProtectedError:
            return render(
                request,
                "Tracker/student_delete.html",
                {
                    "role": role,
                    "student": student,
                    "case_count": Réclamation.objects.filter(
                        étudiant=student
                    ).count(),
                    "deletion_blocked": True,
                },
                status=400,
            )
        return redirect("student-list")
    return render(
        request,
        "Tracker/student_delete.html",
        {"role": role, "student": student, "deletion_blocked": False},
    )


@login_required
def agent_list(request):
    role, profile = _user_role(request.user)
    if role not in ("manager", "superuser"):
        raise PermissionDenied(
            "Only managers or superusers can view the agent overview."
        )

    destinations, selected_destination = _destination_filter(request, role, profile)
    managed_cases = _filter_by_destination(
        _visible_reclamations(request.user, role, profile),
        selected_destination,
    )
    summaries = {
        entry["agent_id"]: entry
        for entry in managed_cases.exclude(agent__isnull=True)
        .values("agent_id")
        .annotate(
            case_count=Count("pk", distinct=True),
            open_count=Count("pk", filter=Q(status="En cours"), distinct=True),
            last_update=Max("suivi_journalier__date"),
        )
    }
    agents = [
        {"agent": agent, **summaries.get(agent.pk, {"case_count": 0, "open_count": 0})}
        for agent in Agent.objects.filter(
            pk__in=managed_cases.exclude(agent__isnull=True).values("agent_id")
        ).select_related("username").order_by("last_name", "first_name")
    ]
    return render(
        request,
        "Tracker/agent_list.html",
        {
            "role": role,
            "agents": agents,
            "destinations": destinations,
            "selected_destination": selected_destination,
        },
    )


@login_required
def notification_list(request):
    role, _profile = _user_role(request.user)
    notifications = Notification.objects.filter(
        recipient=request.user
    ).select_related("reclamation", "reclamation__étudiant")
    return render(
        request,
        "Tracker/notification_list.html",
        {"role": role, "notifications": notifications},
    )


@login_required
def notification_mark_read(request, pk):
    if request.method != "POST":
        raise PermissionDenied("Notifications can only be marked read with POST.")
    _user_role(request.user)
    notification = get_object_or_404(
        Notification.objects.filter(recipient=request.user), pk=pk
    )
    if notification.read_at is None:
        notification.read_at = timezone.now()
        notification.save(update_fields=("read_at",))
    return redirect("reclamation-detail", pk=notification.reclamation_id)
