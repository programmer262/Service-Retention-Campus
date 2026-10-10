from functools import partial
from email.mime.image import MIMEImage
from pathlib import Path

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.db import transaction
from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver
from django.template.loader import render_to_string
from django.utils import timezone

from .models import Agent, Notification, Réclamation


def _send_assignment_email(reclamation, agent, actor_name):
    student = reclamation.étudiant
    context = {
        "agent": agent,
        "actor_name": actor_name,
        "reclamation": reclamation,
        "student": student,
        "student_name": f"{student.first_name} {student.last_name}",
        "destination": student.destination.name,
        "created_at": timezone.localtime(reclamation.created_at),
        "problem_type": reclamation.get_type_de_probléme_display(),
    }
    subject = f"Nouveau dossier attribué : {reclamation.title}"
    text_body = render_to_string(
        "Tracker/email/assignment_notification.txt",
        context,
    )
    html_body = render_to_string(
        "Tracker/email/assignment_notification.html",
        context,
    )
    email = EmailMultiAlternatives(
        subject=subject,
        body=text_body,
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[agent.email_professionel],
    )
    email.attach_alternative(html_body, "text/html")

    logo_path = (
        Path(settings.BASE_DIR)
        / "static"
        / "fields"
        / "Campus International Logo.jpeg"
    )
    logo = MIMEImage(logo_path.read_bytes(), _subtype="jpeg")
    logo.add_header("Content-ID", "<campus-logo>")
    logo.add_header("Content-Disposition", "inline", filename="campus-logo.jpeg")
    email.attach(logo)
    email.send(fail_silently=False)


@receiver(pre_save, sender=Réclamation)
def capture_previous_agent(sender, instance, **kwargs):
    if not instance.pk:
        instance._previous_agent_id = None
        return
    instance._previous_agent_id = (
        sender.objects.filter(pk=instance.pk)
        .values_list("agent_id", flat=True)
        .first()
    )


@receiver(post_save, sender=Réclamation)
def notify_new_case_assignment(sender, instance, created, raw, **kwargs):
    if raw or not instance.agent_id:
        return
    previous_agent_id = getattr(instance, "_previous_agent_id", None)
    if not created and previous_agent_id == instance.agent_id:
        return

    agent = Agent.objects.select_related("username").get(pk=instance.agent_id)
    recipient = agent.username
    actor = instance.assigned_by or instance.created_by
    actor_name = actor.get_full_name() or actor.username if actor else "L’équipe"
    student_name = f"{instance.étudiant.first_name} {instance.étudiant.last_name}"
    message = (
        f"Nouveau dossier « {instance.title} » pour {student_name} "
        f"attribué par {actor_name}."
    )
    Notification.objects.create(
        recipient=recipient,
        reclamation=instance,
        message=message,
    )

    email = agent.email_professionel
    if not email:
        return
    transaction.on_commit(
        partial(
            _send_assignment_email,
            instance,
            agent,
            actor_name,
        )
    )
