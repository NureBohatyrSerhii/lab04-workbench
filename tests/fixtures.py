REQUEST = "Потрібно обрати брокер повідомлень (MQTT чи HTTP REST) для 200 IoT-сенсорів."
CTX = {
    "title": "Вибір брокера телеметрії",
    "context": "200 автономних сенсорів зі слабким Wi-Fi.",
    "drivers": ["енергоефективність", "надійність"],
    "candidate_options": ["MQTT", "HTTP REST"],
}
PROS = {"analyses": [{"option": "MQTT", "points": ["QoS"]}, {"option": "HTTP REST", "points": ["простота"]}]}
CONS = {"analyses": [{"option": "MQTT", "points": ["брокер"]}, {"option": "HTTP REST", "points": ["оверхед"]}]}
GOOD_DRAFT = {
    "title": "Вибір брокера телеметрії",
    "context": "200 автономних сенсорів зі слабким Wi-Fi.",
    "options": [
        {"name": "MQTT", "summary": "Pub/sub протокол.", "pros": ["QoS"], "cons": ["потрібен брокер"]},
        {"name": "HTTP REST", "summary": "Запит-відповідь.", "pros": ["простий"], "cons": ["великий трафік"]},
    ],
    "decision": "Обрано MQTT через менший трафік і підтримку QoS.",
    "chosen_option": "MQTT",
    "consequences": {"positive": ["економія АКБ"], "negative": ["підтримка брокера"]},
}
APPROVE = {"decision": "APPROVE", "comments": []}