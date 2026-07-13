# models.py
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

db = SQLAlchemy()

# ══════════════════════════════════════════════
# SUPPLIERS
# ══════════════════════════════════════════════
SUPPLIERS = {
    "nile_breweries": {
        "name": "Nile Breweries Uganda",
        "contact": "0800-100-200",
        "crates": ["nile_20", "nile_25"]
    },
    "uganda_breweries": {
        "name": "Uganda Breweries Limited",
        "contact": "0800-300-400",
        "crates": ["bell_25"]
    },
    "crown_beverages": {
        "name": "Crown Beverages Limited",
        "contact": "0800-500-600",
        "crates": ["pepsi"]
    },
    "century_bottlers": {
        "name": "Century Bottling Company",
        "contact": "0800-700-800",
        "crates": ["coca_cola"]
    },
}

# ══════════════════════════════════════════════
# CRATE TYPES (with supplier reference)
# ══════════════════════════════════════════════
CRATE_TYPES = {
    "pepsi": {
        "name": "Pepsi Crate",
        "category": "soda",
        "bottles_per_crate": 24,
        "deposit_price": 5000,
        "supplier": "crown_beverages"
    },
    "coca_cola": {
        "name": "Coca-Cola Crate",
        "category": "soda",
        "bottles_per_crate": 24,
        "deposit_price": 5000,
        "supplier": "century_bottlers"
    },
    "bell_25": {
        "name": "Bell Crate (25 bottles)",
        "category": "beer",
        "bottles_per_crate": 25,
        "deposit_price": 7000,
        "supplier": "uganda_breweries"
    },
    "nile_20": {
        "name": "Nile Crate (20 bottles)",
        "category": "beer",
        "bottles_per_crate": 20,
        "deposit_price": 6000,
        "supplier": "nile_breweries"
    },
    "nile_25": {
        "name": "Nile Crate (25 bottles)",
        "category": "beer",
        "bottles_per_crate": 25,
        "deposit_price": 7000,
        "supplier": "nile_breweries"
    },
}


# ══════════════════════════════════════════════
# CUSTOMERS
# ══════════════════════════════════════════════
class Customer(db.Model):
    __tablename__ = 'customer'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(20), nullable=False)
    email = db.Column(db.String(120))
    address = db.Column(db.String(250))
    is_frequent = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    notes = db.Column(db.Text)

    empties_owed = db.relationship('EmptiesOwed', backref='customer',
                                   lazy=True, cascade="all, delete-orphan")
    transactions = db.relationship('Transaction', backref='customer',
                                   lazy=True, cascade="all, delete-orphan")
    reminders = db.relationship('Reminder', backref='customer',
                                lazy=True, cascade="all, delete-orphan")

    def has_outstanding(self):
        return any(e.quantity > 0 or e.loose_bottles > 0
                   for e in self.empties_owed)

    def total_crates_owed(self):
        return {e.crate_type: e.quantity
                for e in self.empties_owed if e.quantity > 0}

    def total_bottles_owed(self):
        return {e.crate_type: e.loose_bottles
                for e in self.empties_owed if e.loose_bottles > 0}


class EmptiesOwed(db.Model):
    __tablename__ = 'empties_owed'
    id = db.Column(db.Integer, primary_key=True)
    customer_id = db.Column(db.Integer, db.ForeignKey('customer.id'),
                            nullable=False)
    crate_type = db.Column(db.String(50), nullable=False)
    quantity = db.Column(db.Integer, default=0)
    loose_bottles = db.Column(db.Integer, default=0)
    last_updated = db.Column(db.DateTime, default=datetime.utcnow,
                             onupdate=datetime.utcnow)


class Transaction(db.Model):
    __tablename__ = 'transaction'
    id = db.Column(db.Integer, primary_key=True)
    customer_id = db.Column(db.Integer, db.ForeignKey('customer.id'),
                            nullable=False)
    crate_type = db.Column(db.String(50), nullable=False)
    transaction_type = db.Column(db.String(10), nullable=False)  # OUT or IN
    crate_quantity = db.Column(db.Integer, default=0)
    bottle_quantity = db.Column(db.Integer, default=0)
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Reminder(db.Model):
    __tablename__ = 'reminder'
    id = db.Column(db.Integer, primary_key=True)
    customer_id = db.Column(db.Integer, db.ForeignKey('customer.id'),
                            nullable=False)
    message = db.Column(db.Text, nullable=False)
    remind_date = db.Column(db.DateTime, nullable=False)
    is_completed = db.Column(db.Boolean, default=False)
    is_dismissed = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    auto_generated = db.Column(db.Boolean, default=False)

    def is_overdue(self):
        return not self.is_completed and self.remind_date <= datetime.utcnow()


class InventoryStock(db.Model):
    __tablename__ = 'inventory_stock'
    id = db.Column(db.Integer, primary_key=True)
    crate_type = db.Column(db.String(50), unique=True, nullable=False)
    full_crates = db.Column(db.Integer, default=0)
    empty_crates = db.Column(db.Integer, default=0)
    loose_empty_bottles = db.Column(db.Integer, default=0)
    last_updated = db.Column(db.DateTime, default=datetime.utcnow,
                             onupdate=datetime.utcnow)


# ══════════════════════════════════════════════
# SUPPLIER PURCHASES (Depot ↔ Supplier)
# ══════════════════════════════════════════════
class SupplierPurchase(db.Model):
    """
    Records movement of crates between depot and supplier.
    - PURCHASE: supplier delivers full crates to depot
    - RETURN:   depot returns empty crates to supplier
    """
    __tablename__ = 'supplier_purchase'
    id = db.Column(db.Integer, primary_key=True)
    supplier_key = db.Column(db.String(50), nullable=False)   # e.g. 'nile_breweries'
    crate_type = db.Column(db.String(50), nullable=False)     # e.g. 'nile_20'
    purchase_type = db.Column(db.String(15), nullable=False)  # 'PURCHASE' or 'RETURN'
    crate_quantity = db.Column(db.Integer, default=0)
    invoice_number = db.Column(db.String(50))
    amount_paid = db.Column(db.Float, default=0)
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


# ══════════════════════════════════════════════
# AUDIT LOG
# ══════════════════════════════════════════════
class AuditLog(db.Model):
    """
    Records destructive/administrative actions (like Date-Range Cleanup)
    so there's always a trail of what was removed, when, and by whom —
    even though this app has no login system. 'performed_by' is the
    Windows username of whoever was signed into the PC at the time,
    since that's the only identity a single-operator local app has.
    """
    __tablename__ = 'audit_log'
    id = db.Column(db.Integer, primary_key=True)
    action = db.Column(db.String(50), nullable=False)
    performed_by = db.Column(db.String(120))
    details = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
