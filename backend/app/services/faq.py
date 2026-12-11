"""Built-in answers used only when Gemini is unavailable (quota, network, key).

Short, widely accepted farming guidance. No numbers specific to a field.
"""
import re

FAQ = [
    (("hello", "hi", "hey", "hii", "hola", "namaste", "good morning", "good evening"),
     "Hello! I am Ask KrishiDhara. Ask me about the weather, whether to irrigate your field, or farming questions."),
    (("who are you", "what are you", "your name"),
     "I am Ask KrishiDhara, a farming assistant in this app. I can share the weather forecast, explain irrigation advice for your field, and answer farming questions."),
    (("thank",), "You are welcome! Ask me anytime."),
    (("drip",),
     "Drip irrigation gives water slowly, drop by drop, directly at the roots of the plant through small pipes. It wastes very little water and keeps leaves dry, which helps reduce disease. It is good for vegetables, fruits and sugarcane."),
    (("sprinkler",),
     "A sprinkler system sprays water in the air like rain. It suits wheat, vegetables and fodder crops. It uses less water than flooding, but wind and midday heat can waste some water."),
    (("save water", "saving water", "water saving", "conserve", "reduce water"),
     "Ways to save water: water early morning or evening, use drip or sprinklers instead of flooding, cover the soil with mulch such as straw, fix leaks, and water only when the soil is really dry. Use the Check now button in this app to see if your field needs water."),
    (("mulch",),
     "Mulching means covering the soil with straw, dry leaves or crop residue. It keeps the soil cool and moist, reduces evaporation and slows weed growth."),
    (("best time", "when to water", "when should i water", "time to irrigate"),
     "Early morning is usually the best time to irrigate. Evening is the next best. Avoid midday, when much of the water evaporates."),
    (("overwater", "over water", "too much water", "waterlogg"),
     "Too much water starves roots of air. Signs are yellowing leaves, wilting even when the soil is wet, and a sour smell. Stop watering, make sure extra water can drain, and wait for the top soil to dry."),
    (("soil moisture",),
     "Soil moisture is the share of water held in the soil. Low moisture means the plant may be thirsty, while very high moisture means no watering is needed. This app uses it, along with the weather and your crop, to advise on irrigation."),
    (("organic", "compost", "manure"),
     "Compost and farmyard manure improve soil structure, so the soil holds water better. Mix them into the soil before sowing."),
]


def lookup(message: str) -> str | None:
    low = message.lower()
    words = set(re.findall(r"[a-z]+", low))
    for keys, answer in FAQ:
        for k in keys:
            if (" " in k and k in low) or (" " not in k and (k in words or (len(k) > 4 and k in low))):
                return answer
    return None