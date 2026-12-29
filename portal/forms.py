"""What the administration types."""

from django import forms

from investigator.liability import ResponsibleParty
from portal import constants
from visit_coordinator import constants as visit_constants


class UnitField(forms.CharField):
    def __init__(self, **kwargs):
        super().__init__(max_length=10, **kwargs)

    def to_python(self, value):
        return super().to_python(value).upper()


class VisitForm(forms.Form):
    unit = UnitField(label="Unidad a la que se le pregunta")
    slot = forms.DateTimeField(
        label="Turno del plomero",
        input_formats=[visit_constants.SLOT_FORMAT],
        widget=forms.DateTimeInput(attrs={"type": "datetime-local"}, format=visit_constants.SLOT_FORMAT),
    )


class PlumberReportForm(forms.Form):
    inspected_unit = UnitField(label="Unidad revisada")
    findings = forms.CharField(
        label="Lo que encontró el plomero",
        max_length=constants.MAX_FINDINGS_LENGTH,
        widget=forms.Textarea(attrs={"rows": 4}),
    )


class DecisionForm(forms.Form):
    """What to do with a report: who pays, or send the plumber again."""

    # The choice hides some fields: the browser must not demand them.
    use_required_attribute = False

    choice = forms.ChoiceField(label="Qué decidís", choices=constants.DECISION_CHOICES)
    responsible_unit = UnitField(label="Unidad que paga", required=False)
    unit = UnitField(label="Unidad a la que se le pregunta", required=False)
    slot = forms.DateTimeField(
        label="Turno del plomero",
        required=False,
        input_formats=[visit_constants.SLOT_FORMAT],
        widget=forms.DateTimeInput(attrs={"type": "datetime-local"}, format=visit_constants.SLOT_FORMAT),
    )
    instructions = forms.CharField(
        label="Qué tiene que revisar el plomero",
        required=False,
        max_length=constants.MAX_INSTRUCTIONS_LENGTH,
        widget=forms.Textarea(attrs={"rows": 3}),
    )

    def clean(self):
        data = super().clean()
        choice = data.get("choice")
        shown = {"choice"}
        if choice == ResponsibleParty.UNIT_OWNER:
            shown.add("responsible_unit")
            self.require("responsible_unit", constants.RESPONSIBLE_UNIT_MISSING)
        if choice == constants.NEW_INSPECTION:
            shown |= {"unit", "slot", "instructions"}
            self.require("unit", constants.VISIT_UNIT_MISSING)
            self.require("slot", constants.VISIT_SLOT_MISSING)
        # A hidden field cannot be fixed, so it cannot stop the form either.
        for name in set(self.errors) - shown:
            del self.errors[name]
            data[name] = None
        return data

    def require(self, name, message):
        if name not in self.errors and not self.cleaned_data.get(name):
            self.add_error(name, message)
