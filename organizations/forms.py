from django import forms

from .models import OrganizationMember, SubscriptionPlan


class SubscriptionPlanSwitchForm(forms.Form):
    plan = forms.ModelChoiceField(
        label='Тариф',
        queryset=SubscriptionPlan.objects.none(),
        widget=forms.Select(attrs={'class': 'form-input'}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['plan'].queryset = SubscriptionPlan.objects.filter(
            is_active=True,
        )


class InvitationForm(forms.Form):
    email = forms.EmailField(
        label='Email',
        widget=forms.EmailInput(attrs={'class': 'form-input'}),
    )
    role = forms.ChoiceField(
        label='Роль',
        choices=OrganizationMember.ROLE_CHOICES,
        widget=forms.Select(attrs={'class': 'form-input'}),
    )

    def clean_role(self):
        role = self.cleaned_data['role']
        allowed_roles = {
            OrganizationMember.ROLE_ADMIN,
            OrganizationMember.ROLE_COACH,
            OrganizationMember.ROLE_ASSISTANT_COACH,
            OrganizationMember.ROLE_ATHLETE,
            OrganizationMember.ROLE_PARENT,
            OrganizationMember.ROLE_VIEWER,
        }

        if role not in allowed_roles:
            raise forms.ValidationError('Эту роль нельзя выдать приглашением.')

        return role
