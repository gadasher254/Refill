# app.py
import os
import sys
import getpass
from flask import (Flask, render_template, request, redirect,
                   url_for, flash, jsonify)
from flask import send_file
import backup_manager
import export_manager
from flask_apscheduler import APScheduler
from datetime import datetime, timedelta
from sqlalchemy.exc import SQLAlchemyError
from models import (db, Customer, EmptiesOwed, Transaction,
                    Reminder, InventoryStock, SupplierPurchase,
                    AuditLog, CRATE_TYPES, SUPPLIERS)
from notifications import generate_auto_reminders
from error_handler import setup_logging, register_error_handlers


def resource_path(relative_path):
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, relative_path)
    return os.path.join(os.path.abspath("."), relative_path)


def get_data_dir():
    if sys.platform == 'win32':
        base = os.environ.get('LOCALAPPDATA', os.path.expanduser('~'))
    else:
        base = os.path.expanduser('~')
    data_dir = os.path.join(base, 'DrinksDepot')
    os.makedirs(data_dir, exist_ok=True)
    return data_dir


def create_app():
    app = Flask(__name__,
                template_folder=resource_path('templates'),
                static_folder=resource_path('static'))
    db_path = os.path.join(get_data_dir(), 'depot.db')
    app.config['SECRET_KEY'] = 'depot-secret-2025'
    app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{db_path}'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {
        'pool_pre_ping': True,   # Prevents stale connections
        'pool_recycle': 300,     # Recycle connections every 5 min
    }
    db.init_app(app)

    # Setup logging and error handlers
    setup_logging(app)
    register_error_handlers(app)

    return app


app = create_app()
scheduler = APScheduler()
scheduler.init_app(app)


@scheduler.task('interval', id='auto_reminders', hours=6)
def scheduled_reminder_check():
    try:
        generate_auto_reminders(app)
    except Exception as e:
        app.logger.error(f'Reminder job failed: {e}')


@app.context_processor
def inject_globals():
    try:
        overdue = Reminder.query.filter(
            Reminder.is_completed == False,
            Reminder.is_dismissed == False,
            Reminder.remind_date <= datetime.utcnow()
        ).count()
        pending = Reminder.query.filter(
            Reminder.is_completed == False,
            Reminder.is_dismissed == False
        ).count()
    except Exception:
        overdue = 0
        pending = 0

    return {
        "overdue_count": overdue,
        "pending_count": pending,
        "CRATE_TYPES": CRATE_TYPES,
        "SUPPLIERS": SUPPLIERS
    }


# Helper: safely convert form fields to int
def safe_int(value, default=0):
    try:
        return int(value) if value else default
    except (ValueError, TypeError):
        return default


def safe_float(value, default=0.0):
    try:
        return float(value) if value else default
    except (ValueError, TypeError):
        return default


# ==== DASHBOARD ====
@app.route('/')
def dashboard():
    customers = Customer.query.all()
    total_customers = len(customers)
    customers_with_debt = sum(1 for c in customers if c.has_outstanding())

    all_owed = {}
    for c in customers:
        for ct, qty in c.total_crates_owed().items():
            all_owed[ct] = all_owed.get(ct, 0) + qty

    overdue_reminders = Reminder.query.filter(
        Reminder.is_completed == False,
        Reminder.remind_date <= datetime.utcnow()
    ).all()

    recent_transactions = Transaction.query.order_by(
        Transaction.created_at.desc()
    ).limit(10).all()
    inventory = InventoryStock.query.all()

    return render_template('dashboard.html',
                           total_customers=total_customers,
                           customers_with_debt=customers_with_debt,
                           all_owed=all_owed,
                           overdue_reminders=overdue_reminders,
                           recent_transactions=recent_transactions,
                           inventory=inventory)


# ==== CUSTOMERS ====
@app.route('/customers')
def customers():
    filter_type = request.args.get('filter', 'all')
    if filter_type == 'frequent':
        custs = Customer.query.filter_by(is_frequent=True).all()
    elif filter_type == 'owing':
        custs = [c for c in Customer.query.all() if c.has_outstanding()]
    else:
        custs = Customer.query.all()
    return render_template('customers.html', customers=custs, filter_type=filter_type)


@app.route('/customers/add', methods=['GET', 'POST'])
def add_customer():
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        phone = request.form.get('phone', '').strip()
        if not name or not phone:
            flash('Name and phone are required.', 'danger')
            return redirect(url_for('add_customer'))

        try:
            customer = Customer(
                name=name, phone=phone,
                email=request.form.get('email', '').strip(),
                address=request.form.get('address', '').strip(),
                is_frequent='is_frequent' in request.form,
                notes=request.form.get('notes', '').strip()
            )
            db.session.add(customer)
            db.session.commit()

            for ct in CRATE_TYPES:
                db.session.add(EmptiesOwed(customer_id=customer.id, crate_type=ct))
            db.session.commit()

            flash(f'Customer "{name}" added!', 'success')
            return redirect(url_for('customer_detail', customer_id=customer.id))
        except Exception as e:
            db.session.rollback()
            app.logger.error(f'Failed to add customer: {e}')
            flash('Could not add customer. Please try again.', 'danger')
            return redirect(url_for('add_customer'))
    return render_template('add_customer.html')


@app.route('/customers/<int:customer_id>')
def customer_detail(customer_id):
    customer = Customer.query.get_or_404(customer_id)
    transactions = Transaction.query.filter_by(
        customer_id=customer_id
    ).order_by(Transaction.created_at.desc()).limit(20).all()
    reminders = Reminder.query.filter_by(
        customer_id=customer_id, is_completed=False
    ).all()
    return render_template('customer_detail.html', customer=customer,
                           transactions=transactions, reminders=reminders)


@app.route('/customers/<int:customer_id>/delete', methods=['POST'])
def delete_customer(customer_id):
    c = Customer.query.get_or_404(customer_id)
    try:
        name = c.name
        db.session.delete(c)
        db.session.commit()
        flash(f'Deleted {name}', 'info')
    except Exception as e:
        db.session.rollback()
        app.logger.error(f'Failed to delete customer: {e}')
        flash('Could not delete customer.', 'danger')
    return redirect(url_for('customers'))


@app.route('/customers/<int:customer_id>/set-empties', methods=['POST'])
def set_empties(customer_id):
    customer = Customer.query.get_or_404(customer_id)
    changes = 0

    try:
        for crate_type in CRATE_TYPES:
            qty = safe_int(request.form.get(f'qty_{crate_type}', 0))
            bottles = safe_int(request.form.get(f'bottles_{crate_type}', 0))

            owed = EmptiesOwed.query.filter_by(
                customer_id=customer_id,
                crate_type=crate_type
            ).first()
            if not owed:
                owed = EmptiesOwed(
                    customer_id=customer_id,
                    crate_type=crate_type,
                    quantity=0,
                    loose_bottles=0
                )
                db.session.add(owed)

            if qty != owed.quantity or bottles != owed.loose_bottles:
                changes += 1

            owed.quantity = qty
            owed.loose_bottles = bottles

        db.session.commit()

        if changes > 0:
            flash(f'✓ Updated {changes} crate type(s) for {customer.name}.', 'success')
        else:
            flash('No changes were made.', 'info')
    except Exception as e:
        db.session.rollback()
        app.logger.error(f'Failed to update empties: {e}')
        flash('Could not update empties.', 'danger')

    return redirect(url_for('customer_detail', customer_id=customer_id))


# ==== TRANSACTIONS ====
@app.route('/transaction', methods=['GET', 'POST'])
def record_transaction():
    customers_list = Customer.query.order_by(Customer.name).all()
    if request.method == 'POST':
        try:
            cid = safe_int(request.form.get('customer_id'))
            ct = request.form.get('crate_type', '')
            tt = request.form.get('transaction_type', 'OUT')
            cq = safe_int(request.form.get('crate_quantity', 0))
            bq = safe_int(request.form.get('bottle_quantity', 0))
            notes = request.form.get('notes', '').strip()

            if not cid or ct not in CRATE_TYPES:
                flash('Please select a valid customer and crate type.', 'danger')
                return redirect(url_for('record_transaction'))

            customer = Customer.query.get_or_404(cid)
            owed = EmptiesOwed.query.filter_by(
                customer_id=cid, crate_type=ct
            ).first()
            if not owed:
                owed = EmptiesOwed(customer_id=cid, crate_type=ct)
                db.session.add(owed)

            if tt == 'OUT':
                owed.quantity += cq
                owed.loose_bottles += bq
            else:
                owed.quantity = max(0, owed.quantity - cq)
                owed.loose_bottles = max(0, owed.loose_bottles - bq)

            db.session.add(Transaction(
                customer_id=cid, crate_type=ct, transaction_type=tt,
                crate_quantity=cq, bottle_quantity=bq, notes=notes
            ))

            if tt == 'OUT' and owed.quantity > 0:
                db.session.add(Reminder(
                    customer_id=cid,
                    message=(f"Collect {owed.quantity} {CRATE_TYPES[ct]['name']} "
                             f"empties from {customer.name} ({customer.phone})"),
                    remind_date=datetime.utcnow() + timedelta(days=3),
                    auto_generated=True
                ))

            db.session.commit()
            flash('Transaction recorded.', 'success')
            return redirect(url_for('customer_detail', customer_id=cid))
        except Exception as e:
            db.session.rollback()
            app.logger.error(f'Failed to record transaction: {e}')
            flash('Could not record transaction. Please try again.', 'danger')

    return render_template('record_transaction.html', customers=customers_list)


# ==== REMINDERS ====
@app.route('/reminders')
def reminders():
    view = request.args.get('view', 'pending')
    if view == 'overdue':
        rems = Reminder.query.filter(
            Reminder.is_completed == False,
            Reminder.remind_date <= datetime.utcnow()
        ).all()
    elif view == 'all':
        rems = Reminder.query.order_by(Reminder.remind_date.desc()).all()
    else:
        rems = Reminder.query.filter_by(
            is_completed=False, is_dismissed=False
        ).all()
    return render_template('reminders.html', reminders=rems, view=view)


@app.route('/reminders/add', methods=['POST'])
def add_reminder():
    try:
        r = Reminder(
            customer_id=safe_int(request.form.get('customer_id')),
            message=request.form.get('message', '').strip(),
            remind_date=datetime.strptime(
                request.form.get('remind_date'), '%Y-%m-%d'
            )
        )
        db.session.add(r)
        db.session.commit()
        flash('Reminder added.', 'success')
    except Exception as e:
        db.session.rollback()
        app.logger.error(f'Failed to add reminder: {e}')
        flash('Could not add reminder.', 'danger')
    return redirect(url_for('reminders'))


@app.route('/reminders/<int:rid>/complete', methods=['POST'])
def complete_reminder(rid):
    r = Reminder.query.get_or_404(rid)
    r.is_completed = True
    db.session.commit()
    return redirect(url_for('reminders'))


@app.route('/reminders/<int:rid>/dismiss', methods=['POST'])
def dismiss_reminder(rid):
    r = Reminder.query.get_or_404(rid)
    r.is_dismissed = True
    db.session.commit()
    return redirect(url_for('reminders'))


# ==== SUPPLIERS ====
@app.route('/suppliers')
def suppliers():
    supplier_data = {}

    for sup_key, sup_info in SUPPLIERS.items():
        crates_summary = []
        total_purchased = 0
        total_returned = 0

        for crate_type in sup_info['crates']:
            purchased = db.session.query(
                db.func.sum(SupplierPurchase.crate_quantity)
            ).filter_by(
                supplier_key=sup_key,
                crate_type=crate_type,
                purchase_type='PURCHASE'
            ).scalar() or 0

            returned = db.session.query(
                db.func.sum(SupplierPurchase.crate_quantity)
            ).filter_by(
                supplier_key=sup_key,
                crate_type=crate_type,
                purchase_type='RETURN'
            ).scalar() or 0

            owed_by_customers = db.session.query(
                db.func.sum(EmptiesOwed.quantity)
            ).filter_by(crate_type=crate_type).scalar() or 0

            sold_out = db.session.query(
                db.func.sum(Transaction.crate_quantity)
            ).filter_by(
                crate_type=crate_type,
                transaction_type='OUT'
            ).scalar() or 0

            returned_by_customers = db.session.query(
                db.func.sum(Transaction.crate_quantity)
            ).filter_by(
                crate_type=crate_type,
                transaction_type='IN'
            ).scalar() or 0

            expected_full = purchased - sold_out
            expected_empty = returned_by_customers - returned

            crates_summary.append({
                'crate_type': crate_type,
                'crate_name': CRATE_TYPES[crate_type]['name'],
                'purchased': purchased,
                'returned_to_supplier': returned,
                'sold_to_customers': sold_out,
                'returned_by_customers': returned_by_customers,
                'owed_by_customers': owed_by_customers,
                'expected_full': expected_full,
                'expected_empty': expected_empty,
            })
            total_purchased += purchased
            total_returned += returned

        supplier_data[sup_key] = {
            'info': sup_info,
            'crates': crates_summary,
            'total_purchased': total_purchased,
            'total_returned': total_returned,
        }

    return render_template('suppliers.html', suppliers=supplier_data)


@app.route('/suppliers/<supplier_key>')
def supplier_detail(supplier_key):
    if supplier_key not in SUPPLIERS:
        flash('Supplier not found.', 'danger')
        return redirect(url_for('suppliers'))

    sup_info = SUPPLIERS[supplier_key]
    purchases = SupplierPurchase.query.filter_by(
        supplier_key=supplier_key
    ).order_by(SupplierPurchase.created_at.desc()).limit(50).all()

    return render_template('supplier_detail.html',
                           supplier_key=supplier_key,
                           supplier=sup_info,
                           purchases=purchases)


@app.route('/suppliers/purchase', methods=['GET', 'POST'])
def record_purchase():
    if request.method == 'POST':
        try:
            supplier_key = request.form.get('supplier_key', '')
            crate_type = request.form.get('crate_type', '')
            purchase_type = request.form.get('purchase_type', 'PURCHASE')
            crate_qty = safe_int(request.form.get('crate_quantity', 0))
            invoice = request.form.get('invoice_number', '').strip()
            amount = safe_float(request.form.get('amount_paid', 0))
            notes = request.form.get('notes', '').strip()

            if not supplier_key or supplier_key not in SUPPLIERS:
                flash('Please select a valid supplier.', 'danger')
                return redirect(url_for('record_purchase'))

            if crate_type not in CRATE_TYPES:
                flash('Please select a valid crate type.', 'danger')
                return redirect(url_for('record_purchase'))

            record = SupplierPurchase(
                supplier_key=supplier_key,
                crate_type=crate_type,
                purchase_type=purchase_type,
                crate_quantity=crate_qty,
                invoice_number=invoice,
                amount_paid=amount,
                notes=notes
            )
            db.session.add(record)

            inv = InventoryStock.query.filter_by(crate_type=crate_type).first()
            if not inv:
                inv = InventoryStock(crate_type=crate_type)
                db.session.add(inv)

            if purchase_type == 'PURCHASE':
                inv.full_crates += crate_qty
            elif purchase_type == 'RETURN':
                inv.empty_crates = max(0, inv.empty_crates - crate_qty)

            db.session.commit()

            supplier_name = SUPPLIERS[supplier_key]['name']
            crate_name = CRATE_TYPES[crate_type]['name']
            action = "received from" if purchase_type == 'PURCHASE' else "returned to"
            flash(f'✓ {crate_qty} {crate_name} {action} {supplier_name}.',
                  'success')
            return redirect(url_for('suppliers'))
        except Exception as e:
            db.session.rollback()
            app.logger.error(f'Failed to record purchase: {e}')
            flash('Could not record purchase. Please try again.', 'danger')

    return render_template('record_purchase.html')


# ==== DATA CLEANUP (Date-Range) ====
# Two record types map onto this app's actual log-like tables:
#   'transactions' -> Transaction  (crate OUT/IN movements with customers)
#   'purchases'    -> SupplierPurchase (crate deliveries/returns with suppliers)
# Two-step flow: /cleanup/preview is READ-ONLY (count only, never deletes).
# /cleanup/execute re-validates and re-counts server-side before deleting,
# and writes the AuditLog row in the SAME transaction as the delete, so a
# deletion can never happen without a matching audit trail entry (or vice
# versa) even if something fails mid-way.
CLEANUP_TYPES = {
    'transactions': (Transaction, 'created_at', 'crate transactions'),
    'purchases': (SupplierPurchase, 'created_at', 'supplier purchase/return records'),
}


def _parse_cleanup_range(payload):
    record_type = payload.get('record_type')
    start_date = payload.get('start_date')
    end_date = payload.get('end_date')

    if record_type not in CLEANUP_TYPES:
        raise ValueError('Please select a valid record type.')
    if not start_date or not end_date:
        raise ValueError('Both a start and end date are required.')

    try:
        start_dt = datetime.strptime(start_date, '%Y-%m-%d')
        end_dt = datetime.strptime(end_date, '%Y-%m-%d') + timedelta(days=1)
    except ValueError:
        raise ValueError('Dates must be in YYYY-MM-DD format.')

    if start_dt >= end_dt:
        raise ValueError('Start date must be before the end date.')

    # Never allow deleting records from today or later — this tool is for
    # clearing out old history, not records staff might still need today.
    today_start = datetime.combine(datetime.today(), datetime.min.time())
    if end_dt > today_start:
        raise ValueError('End date cannot include today or a future date.')

    model, column_name, label = CLEANUP_TYPES[record_type]
    column_attr = getattr(model, column_name)
    return model, column_attr, start_dt, end_dt, label, record_type


@app.route('/cleanup')
def cleanup_page():
    return render_template('cleanup.html')


@app.route('/cleanup/preview', methods=['POST'])
def cleanup_preview():
    payload = request.get_json(force=True, silent=True) or {}
    try:
        model, column_attr, start_dt, end_dt, label, record_type = _parse_cleanup_range(payload)
    except ValueError as e:
        return jsonify({'error': str(e)}), 400

    count = db.session.query(model).filter(
        column_attr >= start_dt, column_attr < end_dt
    ).count()

    return jsonify({
        'record_type': record_type,
        'label': label,
        'start_date': payload['start_date'],
        'end_date': payload['end_date'],
        'count': count,
    })


@app.route('/cleanup/execute', methods=['POST'])
def cleanup_execute():
    payload = request.get_json(force=True, silent=True) or {}
    try:
        model, column_attr, start_dt, end_dt, label, record_type = _parse_cleanup_range(payload)
    except ValueError as e:
        return jsonify({'error': str(e)}), 400

    try:
        # Re-count right before deleting so the audit log reflects what was
        # actually removed, not a possibly-stale count shown earlier in the UI.
        matched_count = db.session.query(model).filter(
            column_attr >= start_dt, column_attr < end_dt
        ).count()

        if matched_count == 0:
            return jsonify({'error': 'No matching records found — nothing to delete.'}), 400

        deleted_count = db.session.query(model).filter(
            column_attr >= start_dt, column_attr < end_dt
        ).delete(synchronize_session=False)

        audit_entry = AuditLog(
            action='DATA_CLEANUP_DELETE',
            performed_by=getpass.getuser(),
            details=(f"Deleted {deleted_count} {label} "
                     f"from {payload['start_date']} to {payload['end_date']}"),
        )
        db.session.add(audit_entry)
        db.session.flush()  # populate audit_entry.id before commit
        audit_log_id = audit_entry.id

        db.session.commit()
    except SQLAlchemyError as e:
        db.session.rollback()
        app.logger.error(f'Cleanup deletion failed: {e}')
        return jsonify({'error': 'Database error — deletion was rolled back, no records were removed.'}), 500

    return jsonify({'deleted_count': deleted_count, 'audit_log_id': audit_log_id})


@app.route('/audit-log')
def audit_log():
    logs = AuditLog.query.order_by(AuditLog.created_at.desc()).limit(200).all()
    return render_template('audit_log.html', logs=logs)


# ==== SEARCH ====
@app.route('/search')
def search():
    query = request.args.get('q', '').strip()
    if not query:
        return redirect(url_for('customers'))

    # Search customers by name or phone
    results = Customer.query.filter(
        db.or_(
            Customer.name.ilike(f'%{query}%'),
            Customer.phone.ilike(f'%{query}%')
        )
    ).all()

    return render_template('search_results.html',
                           query=query, results=results)


# ==== BACKUP ====
@app.route('/backup')
def backup_page():
    backups = backup_manager.list_backups()
    backup_dir = backup_manager.get_backup_dir()
    return render_template('backup.html',
                           backups=backups,
                           backup_dir=backup_dir)


@app.route('/backup/create', methods=['POST'])
def create_backup_now():
    backup_file, error = backup_manager.create_backup()
    if error:
        flash(f'Backup failed: {error}', 'danger')
    else:
        flash(f'✓ Backup created: {os.path.basename(backup_file)}', 'success')
    return redirect(url_for('backup_page'))


@app.route('/backup/restore/<filename>', methods=['POST'])
def restore_backup_route(filename):
    success, message = backup_manager.restore_backup(filename)
    if success:
        flash(f'✓ {message}', 'success')
    else:
        flash(f'Restore failed: {message}', 'danger')
    return redirect(url_for('backup_page'))


@app.route('/backup/cleanup', methods=['POST'])
def cleanup_backups():
    deleted = backup_manager.cleanup_old_backups(keep_days=30)
    flash(f'✓ Cleaned {deleted} old backup(s) (older than 30 days).', 'info')
    return redirect(url_for('backup_page'))


# ==== EXPORT ====
@app.route('/export/customers')
def export_customers_excel():
    custs = Customer.query.order_by(Customer.name).all()
    buffer = export_manager.export_customers(custs, CRATE_TYPES)
    filename = f'customers_{datetime.now().strftime("%Y-%m-%d")}.xlsx'
    return send_file(buffer, as_attachment=True, download_name=filename,
                     mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')


@app.route('/export/transactions')
def export_transactions_excel():
    txns = Transaction.query.order_by(Transaction.created_at.desc()).all()
    buffer = export_manager.export_transactions(txns, CRATE_TYPES)
    filename = f'transactions_{datetime.now().strftime("%Y-%m-%d")}.xlsx'
    return send_file(buffer, as_attachment=True, download_name=filename,
                     mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')


@app.route('/export/suppliers')
def export_suppliers_excel():
    # Build supplier data (same logic as suppliers page)
    supplier_data = {}
    for sup_key, sup_info in SUPPLIERS.items():
        crates_summary = []
        for crate_type in sup_info['crates']:
            purchased = db.session.query(
                db.func.sum(SupplierPurchase.crate_quantity)
            ).filter_by(supplier_key=sup_key, crate_type=crate_type,
                        purchase_type='PURCHASE').scalar() or 0
            returned = db.session.query(
                db.func.sum(SupplierPurchase.crate_quantity)
            ).filter_by(supplier_key=sup_key, crate_type=crate_type,
                        purchase_type='RETURN').scalar() or 0
            owed = db.session.query(
                db.func.sum(EmptiesOwed.quantity)
            ).filter_by(crate_type=crate_type).scalar() or 0
            sold = db.session.query(
                db.func.sum(Transaction.crate_quantity)
            ).filter_by(crate_type=crate_type, transaction_type='OUT').scalar() or 0
            ret_cust = db.session.query(
                db.func.sum(Transaction.crate_quantity)
            ).filter_by(crate_type=crate_type, transaction_type='IN').scalar() or 0

            crates_summary.append({
                'crate_name': CRATE_TYPES[crate_type]['name'],
                'purchased': purchased,
                'returned_to_supplier': returned,
                'sold_to_customers': sold,
                'returned_by_customers': ret_cust,
                'owed_by_customers': owed,
                'expected_full': purchased - sold,
            })
        supplier_data[sup_key] = {'info': sup_info, 'crates': crates_summary}

    buffer = export_manager.export_supplier_summary(supplier_data, CRATE_TYPES)
    filename = f'suppliers_{datetime.now().strftime("%Y-%m-%d")}.xlsx'
    return send_file(buffer, as_attachment=True, download_name=filename,
                     mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')


# ==== PRINT CUSTOMER STATEMENT ====
@app.route('/customers/<int:customer_id>/statement')
def customer_statement(customer_id):
    customer = Customer.query.get_or_404(customer_id)
    transactions = Transaction.query.filter_by(
        customer_id=customer_id
    ).order_by(Transaction.created_at.desc()).limit(50).all()

    total_owed = sum(customer.total_crates_owed().values())

    return render_template('statement.html',
                           customer=customer,
                           transactions=transactions,
                           total_owed=total_owed,
                           print_date=datetime.now())

@scheduler.task('interval', id='auto_backup', hours=24)
def scheduled_backup():
    try:
        backup_manager.auto_backup_if_needed()
        app.logger.info('Auto-backup completed.')
    except Exception as e:
        app.logger.error(f'Auto-backup failed: {e}')
# ==== INIT DATABASE ====
def init_db():
    with app.app_context():
        db.create_all()
        if InventoryStock.query.count() == 0:
            for ct in CRATE_TYPES:
                db.session.add(InventoryStock(crate_type=ct))
            db.session.commit()


# ==== RUN WITH PRODUCTION SERVER ====
def run_production_server(host='127.0.0.1', port=5000):
    """Start the app with Waitress — a stable production server"""
    from waitress import serve
    init_db()
    scheduler.start()
    app.logger.info(f'Starting Waitress server on http://{host}:{port}')
    serve(app, host=host, port=port, threads=4)


if __name__ == '__main__':
    run_production_server()