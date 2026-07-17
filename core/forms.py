from django import forms
from django.contrib.auth.models import User
from django.contrib.auth.forms import UserCreationForm
from .models import DoctorProfile, Appointment

class DoctorRegistrationForm(UserCreationForm):
    license_number = forms.CharField(max_length=50, required=True)
    specialization = forms.CharField(max_length=100, required=True)
    hospital_name = forms.CharField(max_length=200, required=True)
    profile_pic = forms.ImageField(required=False)

    class Meta(UserCreationForm.Meta):
        model = User
        fields = UserCreationForm.Meta.fields

    def save(self, commit=True):
        user = super().save(commit=False)
        if commit:
            user.save()
            DoctorProfile.objects.create(
                user=user,
                license_number=self.cleaned_data['license_number'],
                specialization=self.cleaned_data['specialization'],
                hospital_name=self.cleaned_data['hospital_name'],
                profile_pic=self.cleaned_data.get('profile_pic')
            )
        return user

class AppointmentForm(forms.ModelForm):
    date = forms.DateField(widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control', 'id': 'id_date'}))
    time = forms.ChoiceField(choices=[
        ('', 'Select a time slot'),
        ('09:00', '09:00 AM'), ('09:30', '09:30 AM'),
        ('10:00', '10:00 AM'), ('10:30', '10:30 AM'),
        ('11:00', '11:00 AM'), ('11:30', '11:30 AM'),
        ('12:00', '12:00 PM'), ('12:30', '12:30 PM'),
        ('13:00', '01:00 PM'), ('13:30', '01:30 PM'),
        ('14:00', '02:00 PM'), ('14:30', '02:30 PM'),
        ('15:00', '03:00 PM')
    ], widget=forms.Select(attrs={'class': 'form-control', 'id': 'id_time'}))

    class Meta:
        model = Appointment
        fields = ['payment_method', 'message']
        widgets = {
            'message': forms.Textarea(attrs={'rows': 3, 'class': 'form-control', 'placeholder': 'Optional message for the doctor...'}),
            'payment_method': forms.Select(attrs={'class': 'form-control'}),
        }
