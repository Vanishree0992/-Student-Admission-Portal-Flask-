import os
from flask import Flask, render_template, redirect, url_for, flash, request, session
from config import Config
from models import db, Applicant
from forms import RegistrationForm, AdminLoginForm
from flask_mail import Mail, Message
from twilio.rest import Client


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    db.init_app(app)
    mail = Mail(app)

    # Twilio client if configured
    twilio_client = None
    if app.config.get('TWILIO_ACCOUNT_SID') and app.config.get('TWILIO_AUTH_TOKEN'):
        twilio_client = Client(app.config['TWILIO_ACCOUNT_SID'], app.config['TWILIO_AUTH_TOKEN'])

    # ✅ Create tables immediately at startup (instead of before_first_request)
    with app.app_context():
        db.create_all()

    @app.route('/')
    def index():
        return redirect(url_for('register'))

    @app.route('/register', methods=['GET', 'POST'])
    def register():
        form = RegistrationForm()
        if form.validate_on_submit():
            applicant = Applicant(
                full_name=form.full_name.data,
                email=form.email.data,
                phone=form.phone.data,
                date_of_birth=form.date_of_birth.data,
                notes=form.notes.data
            )
            db.session.add(applicant)
            db.session.commit()

            # Send confirmation email
            try:
                msg = Message('Application Received', recipients=[applicant.email])
                msg.body = f"Hi {applicant.full_name},\n\nWe have received your application. Your application id is {applicant.id}. We'll notify you once our team reviews it."
                mail.send(msg)
            except Exception as e:
                app.logger.warning('Email send failed: %s', e)

            # Send SMS via Twilio if configured and phone provided
            if twilio_client and applicant.phone:
                try:
                    twilio_client.messages.create(
                        body=f"Hello {applicant.full_name}, we received your application (ID: {applicant.id}).",
                        from_=app.config['TWILIO_FROM_NUMBER'],
                        to=applicant.phone
                    )
                except Exception as e:
                    app.logger.warning('Twilio SMS failed: %s', e)

            return render_template('register_success.html', applicant=applicant)
        return render_template('register.html', form=form)

    # Admin login
    @app.route('/admin/login', methods=['GET', 'POST'])
    def admin_login():
        form = AdminLoginForm()
        if form.validate_on_submit():
            if (form.username.data == app.config['ADMIN_USERNAME'] and
                form.password.data == app.config['ADMIN_PASSWORD']):
                session['admin_logged_in'] = True
                return redirect(url_for('admin_panel'))
            flash('Invalid credentials', 'danger')
        return render_template('admin_login.html', form=form)

    def admin_required(func):
        from functools import wraps
        @wraps(func)
        def wrapper(*args, **kwargs):
            if not session.get('admin_logged_in'):
                return redirect(url_for('admin_login'))
            return func(*args, **kwargs)
        return wrapper

    @app.route('/admin/logout')
    def admin_logout():
        session.pop('admin_logged_in', None)
        return redirect(url_for('admin_login'))

    @app.route('/admin/panel')
    @admin_required
    def admin_panel():
        q = request.args.get('q')
        if q:
            applicants = Applicant.query.filter(
                (Applicant.full_name.ilike(f"%{q}%")) | (Applicant.email.ilike(f"%{q}%"))
            ).order_by(Applicant.applied_on.desc()).all()
        else:
            applicants = Applicant.query.order_by(Applicant.applied_on.desc()).all()
        return render_template('admin_panel.html', applicants=applicants)

    @app.route('/admin/applicant/<int:applicant_id>', methods=['GET', 'POST'])
    @admin_required
    def applicant_detail(applicant_id):
        applicant = Applicant.query.get_or_404(applicant_id)
        if request.method == 'POST':
            action = request.form.get('action')
            note = request.form.get('note')
            if action == 'approve':
                applicant.status = 'approved'
            elif action == 'reject':
                applicant.status = 'rejected'
            if note:
                applicant.notes = (applicant.notes or '') + "\n[Admin note] " + note
            db.session.commit()

            # Notify applicant via email/SMS
            try:
                msg = Message(f'Application {applicant.status.title()}', recipients=[applicant.email])
                msg.body = f"Hi {applicant.full_name},\n\nYour application (ID: {applicant.id}) has been {applicant.status}.\n\nRegards."
                mail.send(msg)
            except Exception as e:
                app.logger.warning('Email notify failed: %s', e)

            if twilio_client and applicant.phone:
                try:
                    twilio_client.messages.create(
                        body=f"Your application (ID: {applicant.id}) is {applicant.status}.",
                        from_=app.config['TWILIO_FROM_NUMBER'],
                        to=applicant.phone
                    )
                except Exception as e:
                    app.logger.warning('Twilio notify failed: %s', e)

            flash('Applicant updated and notified', 'success')
            return redirect(url_for('applicant_detail', applicant_id=applicant.id))

        return render_template('applicant_detail.html', applicant=applicant)

    return app


if __name__ == '__main__':
    app = create_app()
    app.run(debug=True)
