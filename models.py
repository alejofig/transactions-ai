from typing import Optional
from pydantic import BaseModel, Field
from datetime import date 

class TransactionModel(BaseModel):
    transaction_name: str = Field(..., description="Name de la transaction")
    amount: float = Field(..., description="Monto de la transacción en formato numérico")
    transaction_date: date = Field(..., description="Fecha de la transacción en formato YYYY-MM-DD")
    category: str = Field(..., description="Categoría según el lugar de la compra")
    transactiontype: str = Field(..., description="Tipo de transacción")
    notes: Optional[str] = Field(None, description="Notas adicionales sobre la transacción")
    receiptimageurl: Optional[str] = Field(None, description="URL de la imagen del recibo")
    receiptimagekey: Optional[str] = Field(None, description="Clave de la imagen del recibo")