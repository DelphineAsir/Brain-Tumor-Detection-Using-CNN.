from django.shortcuts import render, redirect
from .models import MRIImage, DoctorProfile, Appointment
import os
import numpy as np
from PIL import Image
from django.contrib.auth import login, logout
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from .forms import DoctorRegistrationForm, AppointmentForm
from django.contrib.auth.decorators import login_required
from dotenv import load_dotenv
import google.generativeai as genai
import json
import tensorflow as tf

# Load environment variables
load_dotenv()

# Configure Gemini
API_KEY = os.getenv('GEMINI_API_KEY')
if API_KEY:
    genai.configure(api_key=API_KEY)

# Load model (placeholder for when it's ready)
MODEL_PATH = os.path.join(os.getcwd(), 'models', 'Brain_Tumor_Model.h5')

# Global variable to hold the loaded model
_model = None

def get_model():
    global _model
    if _model is None:
        if os.path.exists(MODEL_PATH):
            _model = tf.keras.models.load_model(MODEL_PATH)
        else:
            print(f"Model not found at {MODEL_PATH}")
    return _model

def home(request):
    return render(request, 'core/home.html')

def signup(request):
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect('core:index')
    else:
        form = UserCreationForm()
    return render(request, 'core/signup.html', {'form': form})

def doctor_signup(request):
    if request.method == 'POST':
        form = DoctorRegistrationForm(request.POST, request.FILES)
        if form.is_valid():
            user = form.save()
            # login(request, user) # Don't login yet, wait for approval
            return render(request, 'core/doctor_signup.html', {
                'form': form, 
                'success': 'Registration successful! Please wait for admin approval before logging in.'
            })
    else:
        form = DoctorRegistrationForm()
    return render(request, 'core/doctor_signup.html', {'form': form})

def login_view(request):
    if request.method == 'POST':
        form = AuthenticationForm(data=request.POST)
        if form.is_valid():
            user = form.get_user()
            
            # Check if doctor and approved
            if hasattr(user, 'doctor_profile'):
                if not user.doctor_profile.is_approved:
                    return render(request, 'core/login.html', {
                        'form': form, 
                        'error': 'Your account is awaiting admin approval.'
                    })
            
            login(request, user)
            if 'next' in request.POST:
                return redirect(request.POST.get('next'))
            return redirect('core:dashboard_redirect')
        else:
            return render(request, 'core/login.html', {'form': form, 'error': 'Invalid username or password'})
    else:
        form = AuthenticationForm()
    return render(request, 'core/login.html', {'form': form})

@login_required(login_url='core:login')
def dashboard_redirect(request):
    if request.user.is_superuser:
        return redirect('core:admin_dashboard')
    if hasattr(request.user, 'doctor_profile'):
        return redirect('core:doctor_dashboard')
    return redirect('core:index')

@login_required(login_url='core:login')
def admin_dashboard(request):
    if not request.user.is_superuser:
        return redirect('core:index')
    
    pending_doctors = DoctorProfile.objects.filter(is_approved=False).select_related('user').order_by('-user__date_joined')
    approved_doctors = DoctorProfile.objects.filter(is_approved=True).select_related('user').order_by('-user__date_joined')
    from django.contrib.auth.models import User
    regular_users = User.objects.filter(is_superuser=False, doctor_profile__isnull=True).order_by('-date_joined')
    
    return render(request, 'core/admin_dashboard.html', {
        'pending_doctors': pending_doctors,
        'approved_doctors': approved_doctors,
        'regular_users': regular_users
    })

@login_required(login_url='core:login')
def approve_doctor(request, doctor_id):
    if not request.user.is_superuser:
        return redirect('core:index')
    
    doctor = DoctorProfile.objects.get(id=doctor_id)
    doctor.is_approved = True
    doctor.save()
    return redirect('core:admin_dashboard')

@login_required(login_url='core:login')
def reject_doctor(request, doctor_id):
    if not request.user.is_superuser:
        return redirect('core:index')
    
    doctor = DoctorProfile.objects.get(id=doctor_id)
    user = doctor.user
    doctor.delete()
    user.delete()
    return redirect('core:admin_dashboard')

@login_required(login_url='core:login')
def doctor_dashboard(request):
    if not hasattr(request.user, 'doctor_profile'):
        return redirect('core:index')
    appointments = Appointment.objects.filter(doctor=request.user.doctor_profile).order_by('appointment_date')
    total_amount = sum(appt.amount for appt in appointments if appt.status in ['Confirmed', 'Completed'])
    return render(request, 'core/doctor_dashboard.html', {'appointments': appointments, 'total_amount': total_amount})

@login_required(login_url='core:login')
def doctor_payments(request):
    if not hasattr(request.user, 'doctor_profile'):
        return redirect('core:index')
    appointments = Appointment.objects.filter(
        doctor=request.user.doctor_profile, 
        amount__gt=0,
        status__in=['Confirmed', 'Completed']
    ).order_by('-appointment_date')
    total_amount = sum(appt.amount for appt in appointments)
    return render(request, 'core/doctor_payments.html', {
        'appointments': appointments, 
        'total_amount': total_amount
    })

@login_required(login_url='core:login')
def doctor_profile(request):
    profile = request.user.doctor_profile
    return render(request, 'core/doctor_profile.html', {'profile': profile})

@login_required(login_url='core:login')
def edit_profile(request):
    user = request.user
    is_doctor = hasattr(user, 'doctor_profile')
    
    if request.method == 'POST':
        user.first_name = request.POST.get('first_name', '')
        user.last_name = request.POST.get('last_name', '')
        user.email = request.POST.get('email', '')
        user.save()
        
        if is_doctor:
            profile = user.doctor_profile
            profile.specialization = request.POST.get('specialization', profile.specialization)
            profile.hospital_name = request.POST.get('hospital_name', profile.hospital_name)
            if request.FILES.get('profile_pic'):
                profile.profile_pic = request.FILES.get('profile_pic')
            profile.save()
            return redirect('core:doctor_profile')
        else:
            return redirect('core:index')
            
    return render(request, 'core/edit_profile.html', {'user': user, 'is_doctor': is_doctor})

@login_required(login_url='core:login')
def list_doctors(request):
    doctors = DoctorProfile.objects.filter(is_approved=True)
    return render(request, 'core/doctor_list.html', {'doctors': doctors})

@login_required(login_url='core:login')
def book_appointment(request, doctor_id):
    doctor = DoctorProfile.objects.get(id=doctor_id)
    if request.method == 'POST':
        form = AppointmentForm(request.POST)
        if form.is_valid():
            appointment = form.save(commit=False)
            appointment.user = request.user
            appointment.doctor = doctor
            date = form.cleaned_data['date']
            time_str = form.cleaned_data['time']
            if date and time_str:
                hour, minute = map(int, time_str.split(':'))
                from datetime import datetime, time
                from django.utils import timezone
                naive_dt = datetime.combine(date, time(hour, minute))
                appointment.appointment_date = timezone.make_aware(naive_dt)
            appointment.save()
            return redirect('core:index')
    else:
        form = AppointmentForm()
        
    from django.utils import timezone
    future_appts = Appointment.objects.filter(doctor=doctor, appointment_date__gte=timezone.now(), status__in=['Pending', 'Confirmed'])
    booked_slots = {}
    for appt in future_appts:
        d = appt.appointment_date.strftime('%Y-%m-%d')
        t = appt.appointment_date.strftime('%H:%M')
        if d not in booked_slots:
            booked_slots[d] = []
        booked_slots[d].append(t)
        
    import json
    return render(request, 'core/book_appointment.html', {
        'form': form, 
        'doctor': doctor,
        'booked_slots_json': json.dumps(booked_slots)
    })

def logout_view(request):
    logout(request)
    return redirect('core:home')

@login_required(login_url='core:login')
def index(request):
    images = MRIImage.objects.all().order_by('-uploaded_at')[:5]
    user_appointments = Appointment.objects.filter(user=request.user).order_by('-appointment_date')
    return render(request, 'core/index.html', {
        'images': images,
        'user_appointments': user_appointments
    })

@login_required(login_url='core:login')
def update_appointment_status(request, appointment_id, new_status):
    appointment = Appointment.objects.get(id=appointment_id)
    
    # Security: Only the assigned doctor can update the status
    if not hasattr(request.user, 'doctor_profile') or appointment.doctor != request.user.doctor_profile:
        return redirect('core:index')
    
    if new_status in ['Confirmed', 'Cancelled']:
        appointment.status = new_status
        appointment.save()
        
    return redirect('core:doctor_dashboard')

@login_required(login_url='core:login')
def cancel_appointment(request, appointment_id):
    appointment = Appointment.objects.get(id=appointment_id)
    if appointment.user == request.user and appointment.status == 'Pending':
        appointment.status = 'Cancelled'
        appointment.save()
    return redirect('core:index')

@login_required(login_url='core:login')
def delete_appointment(request, appointment_id):
    appointment = Appointment.objects.get(id=appointment_id)
    is_user = appointment.user == request.user
    is_doctor = hasattr(request.user, 'doctor_profile') and appointment.doctor == request.user.doctor_profile
    if is_user or is_doctor:
        appointment.delete()
    if hasattr(request.user, 'doctor_profile'):
        return redirect('core:doctor_dashboard')
    return redirect('core:index')

@login_required(login_url='core:login')
def delete_user(request, user_id):
    if not request.user.is_superuser:
        return redirect('core:index')
    try:
        user_to_delete = User.objects.get(id=user_id)
        user_to_delete.delete()
    except User.DoesNotExist:
        pass
    return redirect('core:admin_dashboard')

@login_required(login_url='core:login')
def upload_image(request):
    if request.method == 'POST' and request.FILES.get('mri_image'):
        mri_file = request.FILES['mri_image']
        mri_instance = MRIImage.objects.create(image=mri_file)
        
        # Predict
        prediction, probability, details = predict_tumor(mri_instance.image.path)
        
        mri_instance.prediction = prediction
        mri_instance.probability = float(probability)
        mri_instance.save()
        
        return render(request, 'core/index.html', {
            'prediction_result': prediction,
            'probability': f"{probability*100:.2f}%",
            'details': details,
            'image_url': mri_instance.image.url,
            'images': MRIImage.objects.all().order_by('-uploaded_at')[:5] # Context for list
        })
    
    return redirect('core:index')

import time

def predict_tumor(image_path):
    try:
        model = get_model()
        if model is None:
            return "Model Error", 0.0, "Could not load the local model."

        # Preprocess the image
        with Image.open(image_path) as img:
            img = img.convert('RGB')
            img = img.resize((224, 224))
            img_array = np.array(img)
            
        img_array = np.expand_dims(img_array, axis=0)
        
        # Note: Do not divide by 255.0. The model seems to have been trained on raw pixel values or standard ImageNet preprocessing.
        
        predictions = model.predict(img_array)
        
        # Binary classification with output shape (None, 2)
        # Usually: 0 -> No Tumor, 1 -> Tumor Detected
        class_idx = np.argmax(predictions[0])
        confidence = float(predictions[0][class_idx])
        
        if class_idx == 0:
            prediction = "No Tumor"
        else:
            prediction = "Tumor Detected"
            
        details = f"Local model prediction completed successfully. Raw output: {predictions[0]}"
        return prediction, confidence, details

    except Exception as e:
        error_msg = str(e)
        print(f"Local Model Error: {error_msg}")
        return "AI Error", 0.0, f"Error running local model: {error_msg}"
