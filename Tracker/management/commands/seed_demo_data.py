from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from Tracker.models import Agent, Destination, Réclamation, suivi_journalier, étudiant


DEMO_STUDENTS = (
    {
        "name": "France",
        "first_name": "Camille",
        "last_name": "Demo",
        "email": "camille.france@example.test",
        "phone": "+33100000001",
    },
    {
        "name": "UK",
        "first_name": "Oliver",
        "last_name": "Demo",
        "email": "oliver.uk@example.test",
        "phone": "+442000000001",
    },
)

DEMO_CASES = (
    {
        "type": "Problème Agent",
        "title": "Démo — suivi de dossier agent",
        "description": "L’étudiant demande une clarification sur les dernières démarches communiquées.",
        "contact": "Appel téléphonique",
        "note": "Premier échange : les démarches en cours ont été revues avec l’étudiant.",
        "status": "En cours",
    },
    {
        "type": "Remboursement des frais d'écoles",
        "title": "Démo — remboursement des frais d’école",
        "description": "L’étudiant souhaite vérifier le délai de remboursement des frais de scolarité.",
        "contact": "Email",
        "note": "Le justificatif de paiement a été demandé à l’étudiant.",
        "status": "En cours",
    },
    {
        "type": "Problème de RDV",
        "title": "Démo — report de rendez-vous",
        "description": "L’étudiant a besoin d’aide pour retrouver un créneau de rendez-vous disponible.",
        "contact": "Whatsapp",
        "note": "Les disponibilités ont été partagées avec l’étudiant.",
        "status": "Résolu",
    },
    {
        "type": "Rembourseement de frais de bureau",
        "title": "Démo — remboursement de frais de bureau",
        "description": "Une demande de vérification du remboursement de frais de bureau a été reçue.",
        "contact": "Email",
        "note": "La demande a été transmise pour vérification.",
        "status": "En cours",
    },
    {
        "type": "Problème de visa",
        "title": "Démo — question sur le visa",
        "description": "L’étudiant demande une mise à jour sur les pièces de son dossier de visa.",
        "contact": "Appel téléphonique",
        "note": "Les pièces déjà reçues et celles restant à fournir ont été confirmées.",
        "status": "En cours",
    },
    {
        "type": "Problème de logement",
        "title": "Démo — recherche de logement",
        "description": "L’étudiant souhaite être accompagné dans sa recherche de logement.",
        "contact": "Réunion en personne",
        "note": "Les options de logement et les prochaines étapes ont été discutées.",
        "status": "Résolu",
    },
    {
        "type": "Autre",
        "title": "Démo — demande d’information",
        "description": "L’étudiant demande une information complémentaire sur son parcours.",
        "contact": "Autre",
        "note": "La réponse a été transmise et confirmée avec l’étudiant.",
        "status": "Résolu",
    },
)


class Command(BaseCommand):
    help = "Add idempotent synthetic France/UK destinations, students, cases, and interactions."

    @transaction.atomic
    def handle(self, *args, **options):
        agents = list(Agent.objects.select_related("username").order_by("pk"))
        if not agents:
            raise CommandError(
                "Create at least one Agent profile before loading demo cases; "
                "every demo case must be assigned to exactly one agent."
            )

        destinations = {
            entry["name"]: Destination.objects.get_or_create(
                name=entry["name"],
                defaults={"description": f"Destination synthétique de démonstration — {entry['name']}."},
            )[0]
            for entry in DEMO_STUDENTS
        }
        students = {
            entry["name"]: étudiant.objects.get_or_create(
                email=entry["email"],
                defaults={
                    "first_name": entry["first_name"],
                    "last_name": entry["last_name"],
                    "Numéro_Téléphone": entry["phone"],
                    "destination": destinations[entry["name"]],
                },
            )[0]
            for entry in DEMO_STUDENTS
        }

        created_cases = 0
        created_interactions = 0
        for index, case_data in enumerate(DEMO_CASES):
            destination_name = "France" if index % 2 == 0 else "UK"
            student = students[destination_name]
            agent = agents[index % len(agents)]
            reclamation, was_created = Réclamation.objects.get_or_create(
                title=case_data["title"],
                étudiant=student,
                defaults={
                    "agent": agent,
                    "Probléme": case_data["description"],
                    "type_de_probléme": case_data["type"],
                    "status": case_data["status"],
                },
            )
            created_cases += int(was_created)

            initial_status = "En cours"
            interactions = (
                (
                    "Appel téléphonique",
                    f"Premier contact de démonstration pour le dossier « {case_data['title']} ».",
                    initial_status,
                ),
                (
                    case_data["contact"],
                    case_data["note"],
                    case_data["status"],
                ),
            )
            for contact_type, description, status in interactions:
                _, was_created = suivi_journalier.objects.get_or_create(
                    réclamation=reclamation,
                    description=description,
                    defaults={
                        "type_de_contact": contact_type,
                        "status": status,
                        "created_by": agent.username,
                    },
                )
                created_interactions += int(was_created)

        self.stdout.write(
            self.style.SUCCESS(
                "Demo data ready: "
                f"{len(destinations)} destinations, {len(students)} students, "
                f"{created_cases} new cases, {created_interactions} new interactions. "
                "Existing records were kept; each demo case has one assigned agent."
            )
        )
