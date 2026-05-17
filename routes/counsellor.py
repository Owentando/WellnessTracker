# routes/counsellor.py
from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from models import db, Counsellor, Student, Appointment, Availability, RiskFlag, RecurrenceRule
from utils.decorators import role_required
from utils.audit import log_audit
from services.booking_service import BookingService
from services.risk_service import RiskService
from datetime import datetime, timedelta

counsellor_bp = Blueprint('counsellor', __name__, url_prefix='/counsellor')


@counsellor_bp.route('/dashboard')
@login_required
@role_required('counsellor')
def dashboard():
    counsellor = Counsellor.query.get(current_user.id)
    today = datetime.utcnow().date()

    todays_appointments = Appointment.query.filter(
        Appointment.counsellor_id == counsellor.id,
        db.func.date(Appointment.scheduled_time) == today,
        Appointment.status == 'scheduled'
    ).order_by(Appointment.scheduled_time).all()

    flagged_students = RiskFlag.query.filter_by(
        counsellor_id=counsellor.id,
        is_active=True
    ).all()

    workload = counsellor.get_current_workload()
    capacity_percentage = (workload / counsellor.max_daily_appointments) * 100

    return render_template('counsellor/dashboard.html',
                           appointments=todays_appointments,
                           flagged_students=flagged_students,
                           workload=workload,
                           max_capacity=counsellor.max_daily_appointments,
                           capacity_percentage=capacity_percentage)


@counsellor_bp.route('/schedule')
@login_required
@role_required('counsellor')
def view_schedule():
    counsellor = Counsellor.query.get(current_user.id)
    start_date = datetime.utcnow().date()
    end_date = start_date + timedelta(days=7)

    appointments = Appointment.query.filter(
        Appointment.counsellor_id == counsellor.id,
        Appointment.scheduled_time >= start_date,
        Appointment.scheduled_time <= end_date
    ).order_by(Appointment.scheduled_time).all()

    return render_template('counsellor/schedule.html', appointments=appointments)


@counsellor_bp.route('/availability', methods=['GET', 'POST'])
@login_required
@role_required('counsellor')
def manage_availability():
    counsellor = Counsellor.query.get(current_user.id)

    if request.method == 'POST':
        day_of_week = request.form.get('day_of_week', type=int)
        start_time = request.form.get('start_time')
        end_time = request.form.get('end_time')
        is_recurring = request.form.get('is_recurring') == 'on'
        specific_date = request.form.get('specific_date')

        availability = Availability(
            counsellor_id=counsellor.id,
            day_of_week=day_of_week,
            start_time=datetime.strptime(start_time, '%H:%M').time(),
            end_time=datetime.strptime(end_time, '%H:%M').time(),
            is_recurring=is_recurring,
            specific_date=datetime.strptime(specific_date, '%Y-%m-%d').date() if specific_date else None
        )

        db.session.add(availability)
        db.session.commit()

        log_audit(counsellor.id, 'update_availability', 'availability', availability.id)
        flash('Availability updated successfully.', 'success')
        return redirect(url_for('counsellor.manage_availability'))

    availabilities = Availability.query.filter_by(counsellor_id=counsellor.id).all()
    return render_template('counsellor/availability.html', availabilities=availabilities)


@counsellor_bp.route('/students')
@login_required
@role_required('counsellor')
def assigned_students():
    counsellor = Counsellor.query.get(current_user.id)
    students = Student.query.filter_by(primary_counsellor_id=counsellor.id).all()
    return render_template('counsellor/students.html', students=students)


# routes/counsellor.py - REPLACE complete_session function

@counsellor_bp.route('/session/<int:appointment_id>', methods=['GET', 'POST'])
@login_required
@role_required('counsellor')
def complete_session(appointment_id):
    counsellor = Counsellor.query.get(current_user.id)
    appointment = Appointment.query.get_or_404(appointment_id)

    if appointment.counsellor_id != counsellor.id:
        flash('Unauthorized access.', 'danger')
        return redirect(url_for('counsellor.dashboard'))

    if request.method == 'POST':
        notes = request.form.get('notes', '').strip()
        therapy_type = request.form.get('therapy_type')
        risk_level = request.form.get('risk_level')

        appointment.status = 'completed'
        appointment.notes = notes

        # Handle recurring therapy setup
        if therapy_type == 'recurring':
            appointment.is_recurring = True
            frequency = request.form.get('frequency')
            day_of_week = int(request.form.get('day_of_week', appointment.scheduled_time.weekday()))
            start_time_str = request.form.get('start_time', appointment.scheduled_time.strftime('%H:%M'))

            from datetime import datetime, time
            start_time = datetime.strptime(start_time_str, '%H:%M').time()

            # Calculate start date (next week same day)
            next_week = appointment.scheduled_time + timedelta(days=7)

            rule = RecurrenceRule(
                student_id=appointment.student_id,
                counsellor_id=counsellor.id,
                frequency=frequency,
                day_of_week=day_of_week,
                start_time=start_time,
                duration_minutes=appointment.duration_minutes,
                start_date=next_week.date()
            )
            db.session.add(rule)
            db.session.flush()  # Get rule.id without committing

            # Create first recurring appointment immediately
            first_recurring = Appointment(
                student_id=appointment.student_id,
                counsellor_id=counsellor.id,
                scheduled_time=datetime.combine(next_week.date(), start_time),
                session_type=appointment.session_type,
                is_recurring=True,
                recurrence_rule_id=rule.id,
                duration_minutes=appointment.duration_minutes,
                online_link=counsellor.teams_link if appointment.session_type == 'online' else None
            )
            db.session.add(first_recurring)

            # Notify student
            NotificationService.create_notification(
                user_id=appointment.student_id,
                title="Recurring Therapy Scheduled",
                message=f"Your next {frequency} appointment is scheduled for {next_week.strftime('%Y-%m-%d at %H:%M')}",
                type='info'
            )

        if risk_level and risk_level != 'none':
            reason = request.form.get('risk_reason', '')
            RiskService.flag_student(appointment.student_id, counsellor.id, risk_level, reason)

        db.session.commit()
        log_audit(counsellor.id, 'complete_session', 'appointment', appointment.id)
        flash('Session completed successfully.', 'success')
        return redirect(url_for('counsellor.dashboard'))

    return render_template('counsellor/complete_session.html', appointment=appointment)

@counsellor_bp.route('/flag-student/<int:student_id>', methods=['POST'])
@login_required
@role_required('counsellor')
def flag_student(student_id):
    counsellor = Counsellor.query.get(current_user.id)
    risk_level = request.form.get('risk_level')
    reason = request.form.get('reason', '').strip()

    if not reason:
        flash('Please provide a reason for flagging.', 'danger')
        return redirect(url_for('counsellor.assigned_students'))

    RiskService.flag_student(student_id, counsellor.id, risk_level, reason)
    log_audit(counsellor.id, 'flag_student', 'risk_flag', student_id)
    flash('Student flagged successfully.', 'warning')

    return redirect(url_for('counsellor.assigned_students'))


@counsellor_bp.route('/api/toggle-availability', methods=['POST'])
@login_required
@role_required('counsellor')
def toggle_availability():
    counsellor = Counsellor.query.get(current_user.id)
    counsellor.is_available = not counsellor.is_available
    db.session.commit()

    status = 'available' if counsellor.is_available else 'unavailable'
    log_audit(counsellor.id, f'toggle_{status}', 'counsellor', counsellor.id)

    return jsonify({'status': status, 'is_available': counsellor.is_available})