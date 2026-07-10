import uuid
from datetime import datetime
class Transaction:
    """
    Modelo que representa una transacción en el sistema.
    """
    def __init__(self, transaction_name, amount, category, owner,transaction_date,transactiontype, notes='', receiptimageurl='', receiptimagekey='',created_by=''):
        self.id = str(uuid.uuid4())  # Genera un UUID único
        self.created_at = datetime.now().strftime("%Y-%m-%dT%H:%M:%S.%fZ")
        self.updated_at = datetime.now().strftime("%Y-%m-%dT%H:%M:%S.%fZ")
        self.transaction_name = transaction_name
        self.amount = amount
        self.transactiontype =  transactiontype
        self.category = category
        self.owner = owner
        self.notes = notes
        self.receipt_image_url = receiptimageurl
        self.receipt_image_key = receiptimagekey
        self.created_by = created_by
        self.date = transaction_date
