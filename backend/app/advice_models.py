"""Table that remembers every irrigation recommendation and what the farmer did about it.

Imported by routes/predict.py and routes/advice.py, so Base.metadata.create_all() in main.py
creates the table automatically the next time the backend starts.
"""
from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text, func

from app.database import Base


class AdviceLog(Base):
    __tablename__ = "advice_log"

    id = Column(Integer, primary_key=True, index=True)

    # ON DELETE CASCADE: deleting a farmer or field in SQL also removes their advice history.
    farmer_id = Column(Integer, ForeignKey("farmers.id", ondelete="CASCADE"), nullable=False, index=True)
    field_id = Column(Integer, ForeignKey("fields.id", ondelete="CASCADE"), nullable=False, index=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    # What the model said
    irrigation_required = Column(Boolean, nullable=False)
    confidence = Column(Float, nullable=False)
    recommended_amount_mm = Column(Float, nullable=False, default=0.0)
    reason = Column(Text, nullable=True)
    soil_moisture = Column(Float, nullable=True)
    inputs_json = Column(Text, nullable=True)  # every model input, kept so real labels can train a future model

    # What the farmer did: "irrigated", "skipped" or empty (not answered yet)
    feedback = Column(String(20), nullable=True)
    feedback_at = Column(DateTime(timezone=True), nullable=True)