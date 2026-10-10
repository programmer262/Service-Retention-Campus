import csv
from io import StringIO

from django.contrib.auth.models import User
from django.core import mail
from django.core.management import call_command
from django.test import override_settings
from django.test import TestCase
from django.urls import reverse

from .models import (
    Agent,
    Destination,
    Manager,
    Notification,
    Réclamation,
    suivi_journalier,
    étudiant,
)


class RoleBasedWorkspaceTests(TestCase):
    def setUp(self):
        self.manager_user = User.objects.create_user(
            username="manager",
            password="test-password-123",
        )
        self.manager = Manager.objects.create(
            username=self.manager_user,
            first_name="Mina",
            last_name="Manager",
            email_professionel="manager@example.com",
            Numéro_Téléphone="0100000000",
        )
        self.destination = Destination.objects.create(
            name="Paris",
            description="Campus principal",
        )
        self.manager.Destination.add(self.destination)
        self.outside_manager_user = User.objects.create_user(
            username="outside-manager",
            password="test-password-123",
        )
        self.outside_manager = Manager.objects.create(
            username=self.outside_manager_user,
            first_name="Omar",
            last_name="Outside",
            email_professionel="outside-manager@example.com",
            Numéro_Téléphone="0100000004",
        )
        self.other_destination = Destination.objects.create(
            name="Lyon",
            description="Campus secondaire",
        )
        self.manager.Destination.add(self.other_destination)
        self.outside_destination = Destination.objects.create(
            name="Lille",
            description="Hors périmètre",
        )
        self.outside_manager.Destination.add(self.outside_destination)

        self.agent_user = User.objects.create_user(
            username="agent",
            password="test-password-123",
        )
        self.agent = Agent.objects.create(
            username=self.agent_user,
            first_name="Lina",
            last_name="Agent",
            email_professionel="agent@example.com",
            Numéro_Téléphone="0100000001",
        )
        self.other_agent_user = User.objects.create_user(
            username="other-agent",
            password="test-password-123",
        )
        self.other_agent = Agent.objects.create(
            username=self.other_agent_user,
            first_name="Ali",
            last_name="Other",
            email_professionel="other@example.com",
            Numéro_Téléphone="0100000002",
        )
        self.team_leader_user = User.objects.create_user(
            username="leader",
            password="test-password-123",
        )
        self.team_leader = Agent.objects.create(
            username=self.team_leader_user,
            first_name="Sam",
            last_name="Leader",
            email_professionel="leader@example.com",
            Numéro_Téléphone="0100000003",
            is_team_leader=True,
        )

        self.student = étudiant.objects.create(
            first_name="Lina",
            last_name="Martin",
            email="lina@example.com",
            Numéro_Téléphone="0102030405",
            destination=self.destination,
        )
        self.other_student = étudiant.objects.create(
            first_name="Noah",
            last_name="Bernard",
            email="noah@example.com",
            Numéro_Téléphone="0102030406",
            destination=self.outside_destination,
        )
        self.managed_student = étudiant.objects.create(
            first_name="Éva",
            last_name="Petit",
            email="eva@example.com",
            Numéro_Téléphone="0102030407",
            destination=self.other_destination,
        )
        self.reclamation = Réclamation.objects.create(
            title="Accès au portail",
            étudiant=self.student,
            agent=self.agent,
            Probléme="Connexion impossible",
        )
        self.outside_reclamation = Réclamation.objects.create(
            title="Dossier hors périmètre",
            étudiant=self.other_student,
            agent=self.other_agent,
            Probléme="Demande extérieure",
        )
        self.managed_reclamation = Réclamation.objects.create(
            title="Demande à Lyon",
            étudiant=self.managed_student,
            agent=self.other_agent,
            Probléme="Demande dans une destination partagée.",
        )

    def test_dashboard_requires_login(self):
        response = self.client.get(reverse("dashboard"))

        self.assertRedirects(
            response,
            f"{reverse('login')}?next={reverse('dashboard')}",
        )

    def test_login_and_workspace_render_the_campus_logo(self):
        login_response = self.client.get(reverse("login"))
        self.client.force_login(self.agent_user)
        dashboard_response = self.client.get(reverse("dashboard"))
        logo_path = "/static/fields/Campus%20International%20Logo.jpeg"

        self.assertContains(login_response, logo_path)
        self.assertContains(login_response, 'alt="Campus International Privé"')
        self.assertContains(dashboard_response, logo_path)

    def test_builtin_login_redirects_agent_to_dashboard(self):
        response = self.client.post(
            reverse("login"),
            {"username": "agent", "password": "test-password-123"},
        )

        self.assertRedirects(response, reverse("dashboard"))
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 200)

    def test_builtin_login_shows_error_for_invalid_credentials(self):
        response = self.client.post(
            reverse("login"),
            {"username": "agent", "password": "wrong-password"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Please enter a correct username and password")

    def test_logout_ends_session(self):
        self.client.force_login(self.agent_user)

        response = self.client.post(reverse("logout"))

        self.assertRedirects(response, reverse("login"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_manager_sees_only_cases_in_managed_destinations(self):
        self.client.force_login(self.manager_user)

        response = self.client.get(reverse("reclamation-list"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.reclamation.title)
        self.assertContains(response, self.managed_reclamation.title)
        self.assertNotContains(response, self.outside_reclamation.title)

    def test_manager_dashboard_filters_statistics_by_destination(self):
        self.client.force_login(self.manager_user)

        all_destinations = self.client.get(reverse("dashboard"))
        selected_destination = self.client.get(
            reverse("dashboard"),
            {"destination": self.other_destination.pk},
        )

        self.assertEqual(all_destinations.context["stats"]["destination_count"], 2)
        self.assertEqual(all_destinations.context["stats"]["student_count"], 2)
        self.assertEqual(selected_destination.context["stats"]["destination_count"], 1)
        self.assertEqual(selected_destination.context["stats"]["student_count"], 1)
        self.assertContains(selected_destination, self.managed_reclamation.title)
        self.assertNotContains(selected_destination, self.reclamation.title)
        self.assertEqual(
            selected_destination.context["selected_destination"],
            self.other_destination,
        )

    def test_manager_dashboard_rejects_destination_outside_scope(self):
        self.client.force_login(self.manager_user)

        response = self.client.get(
            reverse("dashboard"),
            {"destination": self.outside_destination.pk},
        )

        self.assertEqual(response.status_code, 404)

    def test_manager_agent_activity_can_be_filtered_by_destination(self):
        self.client.force_login(self.manager_user)

        response = self.client.get(
            reverse("agent-list"),
            {"destination": self.destination.pk},
        )

        self.assertEqual(response.status_code, 200)
        summaries = {item["agent"].pk: item for item in response.context["agents"]}
        self.assertEqual(summaries[self.agent.pk]["case_count"], 1)
        self.assertNotIn(self.other_agent.pk, summaries)
        self.assertEqual(response.context["selected_destination"], self.destination)

    def test_manager_activity_feed_is_limited_to_managed_destinations(self):
        suivi_journalier.objects.create(
            réclamation=self.reclamation,
            type_de_contact="Email",
            description="Action de l’agent dans Paris.",
            status="En cours",
            created_by=self.agent_user,
        )
        suivi_journalier.objects.create(
            réclamation=self.outside_reclamation,
            type_de_contact="Email",
            description="Action hors périmètre.",
            status="En cours",
            created_by=self.other_agent_user,
        )
        self.managed_reclamation.created_by = self.team_leader_user
        self.managed_reclamation.save(update_fields=("created_by",))
        self.client.force_login(self.manager_user)

        response = self.client.get(reverse("dashboard"))

        self.assertEqual(response.status_code, 200)
        activity_descriptions = [
            action["description"] for action in response.context["recent_actions"]
        ]
        self.assertIn("Action de l’agent dans Paris.", activity_descriptions)
        self.assertNotIn("Action hors périmètre.", activity_descriptions)
        self.assertIn(
            self.managed_reclamation,
            [
                action["reclamation"]
                for action in response.context["recent_actions"]
                if action["kind"] == "assignment"
            ],
        )

    def test_assignment_creates_private_notification_and_sends_email(self):
        self.client.force_login(self.team_leader_user)
        mail.outbox = []

        with override_settings(
            EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend"
        ):
            with self.captureOnCommitCallbacks(execute=True):
                response = self.client.post(
                    reverse("reclamation-create"),
                    {
                        "title": "Dossier notifié",
                        "type_de_probléme": "Problème de visa",
                        "étudiant": self.student.pk,
                        "agent": self.other_agent.pk,
                        "Probléme": "Une nouvelle demande.",
                    },
                )

        created = Réclamation.objects.get(title="Dossier notifié")
        notification = Notification.objects.get(
            reclamation=created,
            recipient=self.other_agent_user,
        )
        self.assertRedirects(
            response,
            reverse("reclamation-detail", args=(created.pk,)),
        )
        self.assertEqual(created.created_by, self.team_leader_user)
        self.assertIsNone(notification.read_at)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(
            mail.outbox[0].to,
            [self.other_agent.email_professionel],
        )
        self.assertIn(created.title, mail.outbox[0].subject)
        self.assertEqual(len(mail.outbox[0].alternatives), 1)
        html_body, html_content_type = mail.outbox[0].alternatives[0]
        self.assertEqual(html_content_type, "text/html")
        self.assertIn("cid:campus-logo", html_body)
        self.assertIn("Problème de visa", html_body)
        self.assertIn("Lina Martin", html_body)
        self.assertIn("Paris", html_body)
        self.assertIn("Une nouvelle demande.", html_body)
        self.assertIn("Aucune solution renseignée", html_body)
        inline_logos = [
            attachment
            for attachment in mail.outbox[0].attachments
            if getattr(attachment, "get", lambda _key: None)("Content-ID")
            == "<campus-logo>"
        ]
        self.assertEqual(len(inline_logos), 1)
        self.assertEqual(
            inline_logos[0].get_content_type(),
            "image/jpeg",
        )

    def test_reassignment_notifies_new_agent_only_once(self):
        original_notification_count = Notification.objects.filter(
            recipient=self.other_agent_user,
            reclamation=self.reclamation,
        ).count()
        mail.outbox = []
        self.reclamation.agent = self.other_agent
        self.reclamation.save(update_fields=("agent",))
        self.reclamation.save(update_fields=("Probléme",))

        self.assertEqual(
            Notification.objects.filter(
                recipient=self.other_agent_user,
                reclamation=self.reclamation,
            ).count(),
            original_notification_count + 1,
        )
        self.assertEqual(
            Notification.objects.filter(
                recipient=self.agent_user,
                reclamation=self.reclamation,
            ).count(),
            1,
        )

    def test_agent_can_read_only_their_own_assignment_notifications(self):
        own_notification = Notification.objects.filter(
            recipient=self.agent_user,
            reclamation=self.reclamation,
        ).first()
        other_notification = Notification.objects.filter(
            recipient=self.other_agent_user,
            reclamation=self.outside_reclamation,
        ).first()
        self.client.force_login(self.agent_user)

        inbox = self.client.get(reverse("notification-list"))
        forbidden = self.client.post(
            reverse("notification-mark-read", args=(other_notification.pk,))
        )
        opened = self.client.post(
            reverse("notification-mark-read", args=(own_notification.pk,))
        )

        self.assertEqual(inbox.status_code, 200)
        self.assertContains(inbox, own_notification.message)
        self.assertNotContains(inbox, other_notification.message)
        self.assertEqual(forbidden.status_code, 404)
        self.assertRedirects(
            opened,
            reverse("reclamation-detail", args=(self.reclamation.pk,)),
        )
        own_notification.refresh_from_db()
        self.assertIsNotNone(own_notification.read_at)

    def test_manager_can_reassign_case_in_scope_and_new_agent_is_notified(self):
        self.client.force_login(self.manager_user)
        mail.outbox = []

        with override_settings(
            EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend"
        ):
            with self.captureOnCommitCallbacks(execute=True):
                response = self.client.post(
                    reverse("reclamation-assign-agent", args=(self.reclamation.pk,)),
                    {"agent": self.other_agent.pk},
                )

        self.reclamation.refresh_from_db()
        notification = Notification.objects.get(
            recipient=self.other_agent_user,
            reclamation=self.reclamation,
        )
        self.assertRedirects(
            response,
            reverse("reclamation-detail", args=(self.reclamation.pk,)),
        )
        self.assertEqual(self.reclamation.agent, self.other_agent)
        self.assertEqual(self.reclamation.assigned_by, self.manager_user)
        self.assertIn("manager", notification.message)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.other_agent.email_professionel])

    def test_manager_cannot_assign_case_outside_managed_destinations(self):
        self.client.force_login(self.manager_user)

        response = self.client.post(
            reverse("reclamation-assign-agent", args=(self.outside_reclamation.pk,)),
            {"agent": self.agent.pk},
        )

        self.assertEqual(response.status_code, 404)
        self.outside_reclamation.refresh_from_db()
        self.assertEqual(self.outside_reclamation.agent, self.other_agent)

    def test_agent_cannot_reassign_case(self):
        self.client.force_login(self.agent_user)

        response = self.client.post(
            reverse("reclamation-assign-agent", args=(self.reclamation.pk,)),
            {"agent": self.other_agent.pk},
        )

        self.assertEqual(response.status_code, 403)
        self.reclamation.refresh_from_db()
        self.assertEqual(self.reclamation.agent, self.agent)

    def test_reassigning_to_same_agent_does_not_duplicate_notification(self):
        self.client.force_login(self.manager_user)
        initial_notifications = Notification.objects.filter(
            recipient=self.agent_user,
            reclamation=self.reclamation,
        ).count()
        mail.outbox = []

        response = self.client.post(
            reverse("reclamation-assign-agent", args=(self.reclamation.pk,)),
            {"agent": self.agent.pk},
        )

        self.assertRedirects(
            response,
            reverse("reclamation-detail", args=(self.reclamation.pk,)),
        )
        self.assertEqual(
            Notification.objects.filter(
                recipient=self.agent_user,
                reclamation=self.reclamation,
            ).count(),
            initial_notifications,
        )
        self.assertEqual(mail.outbox, [])

    def test_manager_case_list_filters_destination_and_keeps_case_filters(self):
        self.client.force_login(self.manager_user)
        self.managed_reclamation.type_de_probléme = "Problème de visa"
        self.managed_reclamation.save(update_fields=("type_de_probléme",))

        response = self.client.get(
            reverse("reclamation-list"),
            {
                "destination": self.other_destination.pk,
                "type": "Problème de visa",
                "status": "En cours",
                "q": "Lyon",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.managed_reclamation.title)
        self.assertNotContains(response, self.reclamation.title)
        self.assertEqual(response.context["selected_destination"], self.other_destination)
        self.assertEqual(response.context["selected_type"], "Problème de visa")
        self.assertEqual(response.context["selected_status"], "En cours")

    def test_manager_can_export_filtered_cases_as_spreadsheet_table(self):
        self.client.force_login(self.manager_user)
        self.managed_reclamation.type_de_probléme = "Problème de visa"
        self.managed_reclamation.Solution_proposée = '=HYPERLINK("https://example.com")'
        self.managed_reclamation.save(
            update_fields=("type_de_probléme", "Solution_proposée")
        )

        response = self.client.get(
            reverse("reclamation-list"),
            {
                "destination": self.other_destination.pk,
                "type": "Problème de visa",
                "status": "En cours",
                "q": "Lyon",
                "export": "csv",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/csv; charset=utf-8")
        self.assertIn('attachment; filename="reclamations.csv"', response["Content-Disposition"])
        rows = list(
            csv.reader(
                StringIO(response.content.decode("utf-8-sig")),
                delimiter=";",
            )
        )
        self.assertEqual(
            rows[0],
            [
                "Agent",
                "Nom de l'étudiant",
                "Prénom de l'étudiant",
                "Numéro de téléphone",
                "Date de réclamation",
                "La réclamation",
                "Destination",
                "Solution proposée",
                "Status",
            ],
        )
        self.assertEqual(len(rows), 2)
        self.assertEqual(
            rows[1],
            [
                "Ali Other",
                "Petit",
                "Éva",
                "0102030407",
                self.managed_reclamation.created_at.strftime("%d/%m/%Y"),
                "Demande à Lyon\nDemande dans une destination partagée.",
                "Lyon",
                '\'=HYPERLINK("https://example.com")',
                "En cours",
            ],
        )
        self.assertNotIn(self.outside_reclamation.title, rows[1][5])

    def test_reclamation_type_filter_uses_current_model_choices(self):
        self.reclamation.type_de_probléme = "Problème de visa"
        self.reclamation.save(update_fields=("type_de_probléme",))
        self.client.force_login(self.agent_user)

        response = self.client.get(
            reverse("reclamation-list"),
            {"type": "Problème de visa"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.reclamation.title)
        self.assertNotContains(response, self.outside_reclamation.title)
        self.assertEqual(response.context["selected_type"], "Problème de visa")

    def test_manager_can_see_all_agents_with_scoped_activity(self):
        self.client.force_login(self.manager_user)

        response = self.client.get(reverse("agent-list"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.agent.first_name)
        self.assertContains(response, self.other_agent.first_name)
        summaries = {item["agent"].pk: item for item in response.context["agents"]}
        self.assertEqual(summaries[self.agent.pk]["case_count"], 1)
        self.assertEqual(summaries[self.other_agent.pk]["case_count"], 1)

    def test_agent_sees_only_assigned_cases(self):
        self.client.force_login(self.agent_user)

        response = self.client.get(reverse("reclamation-list"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.reclamation.title)
        self.assertNotContains(response, self.outside_reclamation.title)

    def test_unassigned_agent_cannot_open_or_update_another_agents_case(self):
        self.client.force_login(self.other_agent_user)

        response = self.client.get(
            reverse("reclamation-detail", args=(self.reclamation.pk,))
        )

        self.assertEqual(response.status_code, 404)

    def test_assigned_agent_logs_interaction_and_updates_case_status(self):
        self.client.force_login(self.agent_user)

        response = self.client.post(
            reverse("reclamation-detail", args=(self.reclamation.pk,)),
            {
                "type_de_contact": "Email",
                "description": "Pièces justificatives demandées.",
                "status": "Résolu",
            },
        )

        self.assertRedirects(
            response,
            reverse("reclamation-detail", args=(self.reclamation.pk,)),
        )
        self.reclamation.refresh_from_db()
        interaction = suivi_journalier.objects.get(réclamation=self.reclamation)
        self.assertEqual(self.reclamation.status, "Résolu")
        self.assertEqual(interaction.status, self.reclamation.status)
        self.assertEqual(interaction.created_by, self.agent_user)
        self.assertEqual(interaction.description, "Pièces justificatives demandées.")

    def test_team_leader_can_create_and_assign_cases(self):
        self.client.force_login(self.team_leader_user)

        response = self.client.post(
            reverse("reclamation-create"),
            {
                "title": "Nouvelle demande",
                "type_de_probléme": "Problème de visa",
                "étudiant": self.student.pk,
                "agent": self.other_agent.pk,
                "Probléme": "Une demande supplémentaire.",
            },
        )

        created = Réclamation.objects.get(title="Nouvelle demande")
        self.assertRedirects(
            response,
            reverse("reclamation-detail", args=(created.pk,)),
        )
        self.assertEqual(created.agent, self.other_agent)
        self.assertEqual(created.type_de_probléme, "Problème de visa")

    def test_team_leader_form_matches_current_reclamation_fields(self):
        self.client.force_login(self.team_leader_user)

        response = self.client.get(reverse("reclamation-create"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="type_de_probléme"')
        self.assertContains(response, "Problème de visa")
        self.assertContains(response, str(self.student.service_id))

    def test_manager_can_create_edit_and_list_students_in_managed_destinations(self):
        self.client.force_login(self.manager_user)

        list_response = self.client.get(reverse("student-list"))
        self.assertEqual(list_response.status_code, 200)
        self.assertContains(list_response, self.student.email)
        self.assertContains(list_response, self.managed_student.email)
        self.assertNotContains(list_response, self.other_student.email)

        create_response = self.client.post(
            reverse("student-create"),
            {
                "first_name": "Nora",
                "last_name": "Nouveau",
                "email": "nora@example.com",
                "Numéro_Téléphone": "0102030408",
                "destination": self.destination.pk,
            },
        )
        self.assertRedirects(create_response, reverse("student-list"))
        created_student = étudiant.objects.get(email="nora@example.com")
        original_service_id = created_student.service_id

        update_response = self.client.post(
            reverse("student-update", args=(created_student.pk,)),
            {
                "first_name": "Nora",
                "last_name": "Modifiée",
                "email": "nora@example.com",
                "Numéro_Téléphone": "0102030409",
                "destination": self.other_destination.pk,
            },
        )
        self.assertRedirects(update_response, reverse("student-list"))
        created_student.refresh_from_db()
        self.assertEqual(created_student.last_name, "Modifiée")
        self.assertEqual(created_student.destination, self.other_destination)
        self.assertEqual(created_student.service_id, original_service_id)

    def test_manager_cannot_manage_students_outside_assigned_destinations(self):
        self.client.force_login(self.manager_user)

        edit_response = self.client.get(
            reverse("student-update", args=(self.other_student.pk,))
        )
        delete_response = self.client.get(
            reverse("student-delete", args=(self.other_student.pk,))
        )
        outside_create_response = self.client.post(
            reverse("student-create"),
            {
                "first_name": "Outside",
                "last_name": "Student",
                "email": "outside-student@example.com",
                "Numéro_Téléphone": "0102030410",
                "destination": self.outside_destination.pk,
            },
        )

        self.assertEqual(edit_response.status_code, 404)
        self.assertEqual(delete_response.status_code, 404)
        self.assertEqual(outside_create_response.status_code, 200)
        self.assertFalse(
            étudiant.objects.filter(email="outside-student@example.com").exists()
        )

    def test_team_leader_can_create_edit_and_delete_students(self):
        self.client.force_login(self.team_leader_user)
        student = étudiant.objects.create(
            first_name="Delete",
            last_name="Me",
            email="delete-me@example.com",
            Numéro_Téléphone="0102030411",
            destination=self.destination,
        )

        self.assertEqual(self.client.get(reverse("student-list")).status_code, 200)
        create_response = self.client.post(
            reverse("student-create"),
            {
                "first_name": "Global",
                "last_name": "Student",
                "email": "global-student@example.com",
                "Numéro_Téléphone": "0102030412",
                "destination": self.outside_destination.pk,
            },
        )
        self.assertRedirects(create_response, reverse("student-list"))
        created_student = étudiant.objects.get(email="global-student@example.com")

        update_response = self.client.post(
            reverse("student-update", args=(student.pk,)),
            {
                "first_name": "Updated",
                "last_name": "Me",
                "email": student.email,
                "Numéro_Téléphone": student.Numéro_Téléphone,
                "destination": self.destination.pk,
            },
        )
        self.assertRedirects(update_response, reverse("student-list"))
        student.refresh_from_db()
        self.assertEqual(student.first_name, "Updated")

        confirm_response = self.client.get(
            reverse("student-delete", args=(created_student.pk,))
        )
        self.assertEqual(confirm_response.status_code, 200)
        delete_response = self.client.post(
            reverse("student-delete", args=(created_student.pk,))
        )
        self.assertRedirects(delete_response, reverse("student-list"))
        self.assertFalse(étudiant.objects.filter(pk=created_student.pk).exists())

    def test_student_with_cases_cannot_be_deleted(self):
        self.client.force_login(self.team_leader_user)

        confirm_response = self.client.get(
            reverse("student-delete", args=(self.student.pk,))
        )
        delete_response = self.client.post(
            reverse("student-delete", args=(self.student.pk,))
        )

        self.assertEqual(confirm_response.status_code, 200)
        self.assertContains(confirm_response, "Suppression impossible")
        self.assertEqual(delete_response.status_code, 400)
        self.assertTrue(étudiant.objects.filter(pk=self.student.pk).exists())
        self.assertTrue(Réclamation.objects.filter(étudiant=self.student).exists())

    def test_agent_cannot_manage_students(self):
        self.client.force_login(self.agent_user)

        response = self.client.get(reverse("student-list"))

        self.assertEqual(response.status_code, 403)

    def test_manager_cannot_create_or_log_agent_interaction(self):
        self.client.force_login(self.manager_user)

        create_response = self.client.get(reverse("reclamation-create"))
        detail_response = self.client.post(
            reverse("reclamation-detail", args=(self.reclamation.pk,)),
            {
                "type_de_contact": "Email",
                "description": "Mise à jour non autorisée.",
                "status": "Fermé",
            },
        )

        self.assertEqual(create_response.status_code, 403)
        self.assertEqual(detail_response.status_code, 403)
        self.reclamation.refresh_from_db()
        self.assertEqual(self.reclamation.status, "En cours")
        self.assertFalse(suivi_journalier.objects.exists())

    def test_non_superuser_cannot_access_admin(self):
        staff_user = User.objects.create_user(
            username="staff-agent",
            password="test-password-123",
            is_staff=True,
        )
        self.client.force_login(staff_user)

        response = self.client.get(
            reverse("admin:Tracker_réclamation_changelist")
        )

        self.assertEqual(response.status_code, 403)
        self.assertNotIn(self.reclamation.title, response.content.decode())

    def test_superuser_can_access_admin(self):
        superuser = User.objects.create_superuser(
            username="root",
            email="root@example.com",
            password="test-password-123",
        )
        self.client.force_login(superuser)

        response = self.client.get(reverse("admin:index"))

        self.assertEqual(response.status_code, 200)

    def test_superuser_can_open_user_and_group_creation(self):
        superuser = User.objects.create_superuser(
            username="root",
            email="root@example.com",
            password="test-password-123",
        )
        self.client.force_login(superuser)

        user_response = self.client.get(reverse("admin:auth_user_add"))
        group_response = self.client.get(reverse("admin:auth_group_add"))

        self.assertEqual(user_response.status_code, 200)
        self.assertEqual(group_response.status_code, 200)


class DemoDataCommandTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="demo-agent",
            password="test-password-123",
        )
        Agent.objects.create(
            username=self.user,
            first_name="Demo",
            last_name="Agent",
            email_professionel="demo-agent@example.com",
            Numéro_Téléphone="0100000000",
        )

    def test_seed_command_adds_all_problem_types_and_one_agent_per_case(self):
        call_command("seed_demo_data", stdout=StringIO())

        demo_cases = Réclamation.objects.filter(title__startswith="Démo —")
        self.assertEqual(demo_cases.count(), len(Réclamation.Type_choices))
        self.assertSetEqual(
            set(demo_cases.values_list("type_de_probléme", flat=True)),
            {value for value, _label in Réclamation.Type_choices},
        )
        self.assertFalse(demo_cases.filter(agent__isnull=True).exists())
        self.assertEqual(
            étudiant.objects.filter(email__endswith="@example.test").count(),
            2,
        )
        self.assertSetEqual(
            set(
                Destination.objects.filter(name__in=("France", "UK")).values_list(
                    "name", flat=True
                )
            ),
            {"France", "UK"},
        )
        self.assertEqual(
            suivi_journalier.objects.filter(
                réclamation__in=demo_cases
            ).count(),
            demo_cases.count() * 2,
        )

    def test_seed_command_is_idempotent(self):
        call_command("seed_demo_data", stdout=StringIO())
        initial_counts = (
            Destination.objects.filter(name__in=("France", "UK")).count(),
            étudiant.objects.filter(email__endswith="@example.test").count(),
            Réclamation.objects.filter(title__startswith="Démo —").count(),
            suivi_journalier.objects.filter(
                réclamation__title__startswith="Démo —"
            ).count(),
        )

        call_command("seed_demo_data", stdout=StringIO())

        self.assertEqual(
            (
                Destination.objects.filter(name__in=("France", "UK")).count(),
                étudiant.objects.filter(email__endswith="@example.test").count(),
                Réclamation.objects.filter(title__startswith="Démo —").count(),
                suivi_journalier.objects.filter(
                    réclamation__title__startswith="Démo —"
                ).count(),
            ),
            initial_counts,
        )

    def test_seed_command_requires_an_existing_agent_profile(self):
        Agent.objects.all().delete()

        with self.assertRaisesMessage(Exception, "at least one Agent profile"):
            call_command("seed_demo_data", stdout=StringIO())

        self.assertFalse(Destination.objects.filter(name__in=("France", "UK")).exists())
