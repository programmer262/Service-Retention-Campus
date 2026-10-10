from django import forms

from .models import Réclamation, suivi_journalier, étudiant


class StudentForm(forms.ModelForm):
    class Meta:
        model = étudiant
        fields = (
            "first_name",
            "last_name",
            "email",
            "Numéro_Téléphone",
            "destination",
        )
        labels = {
            "first_name": "Prénom",
            "last_name": "Nom",
            "email": "E-mail",
            "Numéro_Téléphone": "Numéro de téléphone",
            "destination": "Destination",
        }
        widgets = {
            "first_name": forms.TextInput(attrs={"autocomplete": "given-name"}),
            "last_name": forms.TextInput(attrs={"autocomplete": "family-name"}),
            "email": forms.EmailInput(attrs={"autocomplete": "email"}),
            "Numéro_Téléphone": forms.TextInput(attrs={"autocomplete": "tel"}),
        }

    def __init__(self, *args, destinations, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["destination"].queryset = destinations.order_by("name")


class StudentChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, student):
        return (
            f"{student.first_name} {student.last_name} · "
            f"{student.destination.name} · ID {student.service_id}"
        )


class ReclamationCreateForm(forms.ModelForm):
    étudiant = StudentChoiceField(
        queryset=étudiant.objects.none(),
        label="Étudiant",
        empty_label="Choisir un étudiant",
    )

    class Meta:
        model = Réclamation
        fields = ("title", "type_de_probléme", "étudiant", "agent", "Probléme")
        labels = {
            "title": "Titre du dossier",
            "type_de_probléme": "Type de problème",
            "agent": "Agent responsable",
            "Probléme": "Description de la demande",
        }
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "Ex. Accès au portail étudiant"}),
            "type_de_probléme": forms.Select(),
            "Probléme": forms.Textarea(
                attrs={"rows": 4, "placeholder": "Décrivez la demande ou le problème initial."}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["étudiant"].queryset = étudiant.objects.select_related(
            "destination"
        ).order_by("last_name", "first_name", "pk")
        self.fields["agent"].queryset = self.fields["agent"].queryset.order_by(
            "last_name", "first_name"
        )
        self.fields["agent"].required = True
        self.fields["agent"].label = "Agent responsable"


class ReclamationAssignmentForm(forms.ModelForm):
    class Meta:
        model = Réclamation
        fields = ("agent",)
        labels = {"agent": "Nouvel agent responsable"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["agent"].queryset = self.fields["agent"].queryset.order_by(
            "last_name", "first_name"
        )
        self.fields["agent"].required = True


class InteractionForm(forms.ModelForm):
    class Meta:
        model = suivi_journalier
        fields = ("type_de_contact", "description", "status")
        labels = {
            "type_de_contact": "Canal de contact",
            "description": "Résumé et prochaines étapes",
            "status": "Statut du dossier après ce contact",
        }
        widgets = {
            "description": forms.Textarea(
                attrs={"rows": 4, "placeholder": "Notez le résultat et les prochaines étapes."}
            ),
        }
