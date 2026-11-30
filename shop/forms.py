"""
CartIQ forms.

Forms handle validation of user-submitted data.
Django forms:
  - Define field types and constraints
  - Validate input (clean() methods)
  - Render HTML widgets
  - Protect against CSRF (when used with {% csrf_token %})

UserCreationForm provides username, password1, password2 with hashing.
We extend it with email and name fields.
"""

from decimal import Decimal
from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User


class RegistrationForm(UserCreationForm):
    """
    Extended registration form.
    Inherits from UserCreationForm which handles:
      - username uniqueness validation
      - password strength validation
      - password confirmation (password1 == password2)
      - secure password hashing on save()
    """
    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(attrs={'autocomplete': 'email'}),
    )
    first_name = forms.CharField(max_length=50, required=False)
    last_name = forms.CharField(max_length=50, required=False)

    class Meta:
        model = User
        fields = ('username', 'first_name', 'last_name', 'email', 'password1', 'password2')

    def clean_email(self):
        """Validate email is unique (UserCreationForm doesn't check this by default)."""
        email = self.cleaned_data.get('email', '').lower().strip()
        if User.objects.filter(email=email).exists():
            raise forms.ValidationError('An account with this email already exists.')
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data['email']
        user.first_name = self.cleaned_data.get('first_name', '')
        user.last_name = self.cleaned_data.get('last_name', '')
        if commit:
            user.save()
        return user
