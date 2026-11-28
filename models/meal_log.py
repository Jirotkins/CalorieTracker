from datetime import datetime
from sqlalchemy import Integer, String, Float, ForeignKey, DateTime
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .base import Base

class MealLog(Base):
    __tablename__ = "meal_log"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    
    food_id: Mapped[int | None] = mapped_column(ForeignKey("food.id"), nullable=True)
    recipe_id: Mapped[int | None] = mapped_column(ForeignKey("recipes.id"), nullable=True)
    portion_id: Mapped[int | None] = mapped_column(ForeignKey("food_portions.id"), nullable=True)
    recipe_portion_id: Mapped[int | None] = mapped_column(ForeignKey("recipe_portions.id"), nullable=True)
    
    date_consumed: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    meal_type: Mapped[str] = mapped_column(String) 
    amount_grams: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Rychlý zápis (bez jídla v katalogu): název + hodnoty na 100 g uložené přímo v záznamu
    custom_name: Mapped[str | None] = mapped_column(String, nullable=True)
    custom_calories_per_100g: Mapped[int | None] = mapped_column(Integer, nullable=True)
    custom_fat_per_100g: Mapped[float | None] = mapped_column(Float, nullable=True)
    custom_saturates_per_100g: Mapped[float | None] = mapped_column(Float, nullable=True)
    custom_carbs_per_100g: Mapped[float | None] = mapped_column(Float, nullable=True)
    custom_sugar_per_100g: Mapped[float | None] = mapped_column(Float, nullable=True)
    custom_protein_per_100g: Mapped[float | None] = mapped_column(Float, nullable=True)
    custom_salt_per_100g: Mapped[float | None] = mapped_column(Float, nullable=True)

    user = relationship("User", back_populates="meal_logs")
    food = relationship("Food")
    recipe = relationship("Recipe")
    portion = relationship("FoodPortion")
    recipe_portion = relationship("RecipePortion")
