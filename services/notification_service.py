# services/notification_service.py
from models import db, Notification
from datetime import datetime, timedelta
from models import db, Notification, Appointment, Counsellor, Student

class NotificationService:
    @staticmethod
    def check_follow_up_reminders():
        """Check for students needing follow-up and notify counsellors"""
        # Find appointments completed 6-7 days ago (due for follow-up)
        week_ago = datetime.utcnow() - timedelta(days=7)
        six_days_ago = datetime.utcnow() - timedelta(days=6)

        # Get completed appointments from 6-7 days ago
        old_appointments = Appointment.query.filter(
            Appointment.status == 'completed',
            Appointment.scheduled_time >= week_ago,
            Appointment.scheduled_time <= six_days_ago,
            Appointment.is_recurring == False  # Not already in recurring schedule
        ).all()

        notifications_sent = []

        for appt in old_appointments:
            # Check if student has upcoming appointment with same counsellor
            has_upcoming = Appointment.query.filter(
                Appointment.student_id == appt.student_id,
                Appointment.counsellor_id == appt.counsellor_id,
                Appointment.scheduled_time > datetime.utcnow(),
                Appointment.status == 'scheduled'
            ).first()

            if not has_upcoming:
                # Send reminder to counsellor
                notif = NotificationService.create_notification(
                    user_id=appt.counsellor_id,
                    title="Follow-up Reminder",
                    message=f"Student {appt.student.get_full_name()} hasn't booked a follow-up. Last session was {appt.scheduled_time.strftime('%Y-%m-%d')}.",
                    type='warning'
                )
                notifications_sent.append(notif)

        return notifications_sent

    @staticmethod
    def get_user_notifications(user_id, unread_only=False):
        """Get notifications for user"""
        query = Notification.query.filter_by(user_id=user_id)
        if unread_only:
            query = query.filter_by(is_read=False)
        return query.order_by(Notification.created_at.desc()).all()

    @staticmethod
    def mark_notification_read(notification_id):
        """Mark a notification as read"""
        notif = Notification.query.get(notification_id)
        if notif:
            notif.is_read = True
            notif.read_at = datetime.utcnow()
            db.session.commit()
        return notif
    @staticmethod
    def create_notification(user_id, title, message, type='info'):
        notification = Notification(
            user_id=user_id,
            title=title,
            message=message,
            type=type
        )
        db.session.add(notification)
        db.session.commit()
        return notification

    @staticmethod
    def notify_counsellor_new_booking(counsellor_id, appointment):
        return NotificationService.create_notification(
            user_id=counsellor_id,
            title="New Appointment Booking",
            message=f"New appointment scheduled for {appointment.scheduled_time.strftime('%Y-%m-%d %H:%M')}",
            type='info'
        )

    @staticmethod
    def notify_counsellor_cancellation(counsellor_id, appointment):
        return NotificationService.create_notification(
            user_id=counsellor_id,
            title="Appointment Cancelled",
            message=f"Appointment on {appointment.scheduled_time.strftime('%Y-%m-%d %H:%M')} has been cancelled.",
            type='warning'
        )

    @staticmethod
    def notify_emergency(counsellor_id, student_id, reason):
        from models import Student
        student = Student.query.get(student_id)
        return NotificationService.create_notification(
            user_id=counsellor_id,
            title="🚨 EMERGENCY SESSION REQUEST",
            message=f"Emergency request from {student.get_full_name()}. Reason: {reason[:100]}...",
            type='emergency'
        )

    @staticmethod
    def notify_follow_up_reminder(counsellor_id, student_id):
        from models import Student
        student = Student.query.get(student_id)
        return NotificationService.create_notification(
            user_id=counsellor_id,
            title="Follow-up Reminder",
            message=f"Time to schedule follow-up with {student.get_full_name()}",
            type='info'
        )