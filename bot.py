import telebot
import requests
from telebot import types
import os
from dotenv import load_dotenv

load_dotenv()

TOKEN = os.getenv('TELEGRAM_BOT_TOKEN')
WEATHER_API = os.getenv('WEATHER_API_KEY')

if not TOKEN:
    raise ValueError("TELEGRAM_BOT_TOKEN не найден в .env файле!")
if not WEATHER_API:
    raise ValueError("WEATHER_API_KEY не найден в .env файле!")

bot = telebot.TeleBot(TOKEN)

users = {}

user_states = {}

@bot.message_handler(commands=['start'])
def start(message):
    user_id = message.from_user.id
    bot.send_message(message.chat.id, "Привет! Я бот для трекинга воды и калорий. \n \
        Команды: \n /set_profile - настроить профиль \n /log_water - записать воду \
        \n /log_food - записать еду \
        \n /log_workout - записать тренировку \n \
        /check_progress - посмотреть прогресс")

@bot.message_handler(commands=['set_profile'])
def set_profile(message):
    user_id = message.from_user.id
    user_states[user_id] = {'step': 'weight'}
    bot.send_message(message.chat.id, "Введите ваш вес (в кг):")

@bot.message_handler(commands=['log_water'])
def log_water_command(message):
    user_id = message.from_user.id
    if user_id not in users:
        bot.send_message(message.chat.id, "Сначала настройте профиль /set_profile")
        return
    
    args = message.text.split()
    if len(args) < 2:
        bot.send_message(message.chat.id, "Используйте: /log_water <количество в мл>")
        return
    
    try:
        amount = int(args[1])
        users[user_id]['logged_water'] += amount
        remaining = users[user_id]['water_goal'] - users[user_id]['logged_water']
        bot.send_message(message.chat.id, f"Записано {amount} мл воды.\nОсталось: {max(0, remaining)} мл")
    except:
        bot.send_message(message.chat.id, "Введите корректное число")

@bot.message_handler(commands=['log_food'])
def log_food_command(message):
    user_id = message.from_user.id
    if user_id not in users:
        bot.send_message(message.chat.id, "Сначала настройте профиль /set_profile")
        return
    
    args = message.text.split(maxsplit=1)
    if len(args) < 2:
        bot.send_message(message.chat.id, "Используйте: /log_food <название продукта>")
        return
    
    product_name = args[1]
    food_info = get_food_info(product_name)
    
    if food_info:
        user_states[user_id] = {
            'step': 'food_grams',
            'food_info': food_info
        }
        bot.send_message(message.chat.id, f"{food_info['name']} — {food_info['calories']} ккал на 100 г.\nСколько грамм вы съели?")
    else:
        bot.send_message(message.chat.id, "Продукт не найден")

@bot.message_handler(commands=['log_workout'])
def log_workout_command(message):
    user_id = message.from_user.id
    if user_id not in users:
        bot.send_message(message.chat.id, "Сначала настройте профиль /set_profile")
        return
    
    args = message.text.split()
    if len(args) < 3:
        bot.send_message(message.chat.id, "Используйте: /log_workout <тип> <время в минутах>")
        return
    
    workout_type = args[1]
    try:
        minutes = int(args[2])
        calories_burned = calculate_workout_calories(workout_type, minutes)
        water_needed = (minutes // 30) * 200
        
        users[user_id]['burned_calories'] += calories_burned
        users[user_id]['water_goal'] += water_needed
        
        bot.send_message(message.chat.id, f"{workout_type.capitalize()} {minutes} минут — {calories_burned} ккал.\nДополнительно: выпейте {water_needed} мл воды.")
    except:
        bot.send_message(message.chat.id, "Введите корректные данные")

@bot.message_handler(commands=['check_progress'])
def check_progress(message):
    user_id = message.from_user.id
    if user_id not in users:
        bot.send_message(message.chat.id, "Сначала настройте профиль /set_profile")
        return
    
    user = users[user_id]
    water_remaining = max(0, user['water_goal'] - user['logged_water'])
    calorie_balance = user['logged_calories'] - user['burned_calories']
    
    progress_text = f"""📊 Прогресс:

Вода:
- Выпито: {user['logged_water']} мл из {user['water_goal']} мл.
- Осталось: {water_remaining} мл.

Калории:
- Потреблено: {user['logged_calories']} ккал из {user['calorie_goal']} ккал.
- Сожжено: {user['burned_calories']} ккал.
- Баланс: {calorie_balance} ккал."""
    
    bot.send_message(message.chat.id, progress_text)

@bot.message_handler(func=lambda message: True)
def handle_text(message):
    user_id = message.from_user.id
    
    if user_id not in user_states:
        return
    
    state = user_states[user_id]
    
    if state['step'] == 'weight':
        try:
            users.setdefault(user_id, {})
            users[user_id]['weight'] = int(message.text)
            user_states[user_id]['step'] = 'height'
            bot.send_message(message.chat.id, "Введите ваш рост (в см):")
        except:
            bot.send_message(message.chat.id, "Введите число")
    
    elif state['step'] == 'height':
        try:
            users[user_id]['height'] = int(message.text)
            user_states[user_id]['step'] = 'age'
            bot.send_message(message.chat.id, "Введите ваш возраст:")
        except:
            bot.send_message(message.chat.id, "Введите число")
    
    elif state['step'] == 'age':
        try:
            users[user_id]['age'] = int(message.text)
            user_states[user_id]['step'] = 'activity'
            bot.send_message(message.chat.id, "Сколько минут активности у вас в день?")
        except:
            bot.send_message(message.chat.id, "Введите число")
    
    elif state['step'] == 'activity':
        try:
            users[user_id]['activity'] = int(message.text)
            user_states[user_id]['step'] = 'city'
            bot.send_message(message.chat.id, "В каком городе вы находитесь?")
        except:
            bot.send_message(message.chat.id, "Введите число")
    
    elif state['step'] == 'city':
        city = message.text
        users[user_id]['city'] = city
        
        temp = get_temperature(city)
        
        water_goal = calculate_water_goal(users[user_id]['weight'], users[user_id]['activity'], temp)
        calorie_goal = calculate_calorie_goal(users[user_id]['weight'], users[user_id]['height'], users[user_id]['age'], users[user_id]['activity'])
        
        users[user_id]['water_goal'] = water_goal
        users[user_id]['calorie_goal'] = calorie_goal
        users[user_id]['logged_water'] = 0
        users[user_id]['logged_calories'] = 0
        users[user_id]['burned_calories'] = 0
        
        bot.send_message(message.chat.id, f"Профиль настроен! \n \
        Ваша норма воды: {water_goal} мл \n \
        Ваша норма калорий: {calorie_goal} ккал")
        
        del user_states[user_id]
    
    elif state['step'] == 'food_grams':
        try:
            grams = int(message.text)
            food_info = state['food_info']
            calories = (food_info['calories'] * grams) / 100
            
            users[user_id]['logged_calories'] += calories
            
            bot.send_message(message.chat.id, f"Записано: {calories:.1f} ккал.")
            del user_states[user_id]
        except:
            bot.send_message(message.chat.id, "Введите число")

def calculate_water_goal(weight, activity, temp):
    base = weight * 30
    activity_water = (activity // 30) * 500
    temp_water = 750 if temp > 25 else 0
    return base + activity_water + temp_water

def calculate_calorie_goal(weight, height, age, activity):
    bmr = 10 * weight + 6.25 * height - 5 * age
    activity_calories = (activity // 30) * 300
    return int(bmr + activity_calories)

def get_temperature(city):
    try:
        url = f"http://api.openweathermap.org/data/2.5/weather?q={city}&appid={WEATHER_API}&units=metric"
        response = requests.get(url)
        if response.status_code == 200:
            data = response.json()
            return data['main']['temp']
    except:
        pass
    return 20

def get_food_info(product_name):
    url = f"https://world.openfoodfacts.org/cgi/search.pl?action=process&search_terms={product_name}&json=true"
    response = requests.get(url)
    if response.status_code == 200:
        data = response.json()
        products = data.get('products', [])
        if products:
            first_product = products[0]
            return {
                'name': first_product.get('product_name', 'Неизвестно'),
                'calories': first_product.get('nutriments', {}).get('energy-kcal_100g', 0)
            }
    return None

def calculate_workout_calories(workout_type, minutes):
    calories_per_minute = {
        'бег': 10,
        'ходьба': 5,
        'плавание': 8,
        'велосипед': 7,
        'фитнес': 6
    }
    return calories_per_minute.get(workout_type.lower(), 5) * minutes

print("Бот запущен...")
bot.polling(none_stop=True)
