import requests
from datetime import datetime, timedelta
from collections import defaultdict
from django.shortcuts import render
from django.conf import settings
from django.views.decorators.http import require_http_methods

OWM_API_KEY = settings.OPENWEATHER_API_KEY
BASE_WEATHER_URL = "https://api.openweathermap.org/data/2.5/weather"
BASE_FORECAST_URL = "https://api.openweathermap.org/data/2.5/forecast"  # 5 day / 3 hour

def kelvin_to_celsius(k):
    return round(k - 273.15, 1)

def choose_midday_forecast(grouped_forecasts):
    """
    For each date, prefer forecasts around 12:00. Fallback to first available if not present.
    grouped_forecasts: list of forecast dicts for that date
    """
    for item in grouped_forecasts:
        if item['dt_txt'].endswith("12:00:00"):
            return item
    # fallback: pick median or first
    return grouped_forecasts[len(grouped_forecasts)//2]

@require_http_methods(["GET", "POST"])
def index(request):
    context = {}
    last_city = request.session.get('last_city', '')

    city = ''
    if request.method == 'POST':
        city = request.POST.get('city', '').strip()
    else:
        city = last_city

    if not city:
        return render(request, 'weather/index.html', {'context': context, 'city': ''})

    # call current weather
    params_cur = {'q': city, 'appid': OWM_API_KEY}
    r_cur = requests.get(BASE_WEATHER_URL, params=params_cur, timeout=10)

    if r_cur.status_code != 200:
        # handle errors like city not found
        try:
            data_error = r_cur.json()
            message = data_error.get('message', 'Could not retrieve weather.')
        except Exception:
            message = 'Could not retrieve weather. Please try again.'
        context['error'] = f"{message.capitalize()} (Check city name or API key.)"
        return render(request, 'weather/index.html', {'context': context, 'city': city})

    cur = r_cur.json()
    current_weather = {
        'city': f"{cur['name']}, {cur['sys'].get('country', '')}",
        'temperature': kelvin_to_celsius(cur['main']['temp']),
        'condition': cur['weather'][0]['main'],
        'description': cur['weather'][0]['description'].title(),
        'humidity': cur['main']['humidity'],
        'icon': cur['weather'][0]['icon'],  # e.g., 01d
    }

    # call forecast
    params_fc = {'q': city, 'appid': OWM_API_KEY}
    r_fc = requests.get(BASE_FORECAST_URL, params=params_fc, timeout=10)

    forecast_list = []
    if r_fc.status_code == 200:
        fc_json = r_fc.json()
        raw_list = fc_json.get('list', [])  # 3-hourly forecasts
        # group by date string YYYY-MM-DD
        grouped = defaultdict(list)
        for item in raw_list:
            date_str = item['dt_txt'].split(' ')[0]
            grouped[date_str].append(item)

        # get today and next 5 days (skip if same day? include current day as day0)
        today = datetime.utcnow().date()
        day_forecasts = []
        days_checked = 0
        # iterate the next 6 days to collect up to 5 days of forecasts (exclude today if want next days)
        date_cursor = today
        while len(day_forecasts) < 5:
            date_cursor_str = date_cursor.strftime("%Y-%m-%d")
            if date_cursor_str in grouped:
                chosen = choose_midday_forecast(grouped[date_cursor_str])
                day_forecasts.append(chosen)
            # move to next day
            date_cursor = date_cursor + timedelta(days=1)
            days_checked += 1
            if days_checked > 7:  # safety break
                break

        # Transform into friendly format
        for item in day_forecasts:
            dt = datetime.strptime(item['dt_txt'], "%Y-%m-%d %H:%M:%S")
            forecast_list.append({
                'date': dt.strftime("%a, %d %b"),
                'temperature': kelvin_to_celsius(item['main']['temp']),
                'condition': item['weather'][0]['main'],
                'description': item['weather'][0]['description'].title(),
                'icon': item['weather'][0]['icon'],
            })

    else:
        context['forecast_error'] = "Could not fetch 5-day forecast."

    # store last searched city in session
    request.session['last_city'] = city

    context.update({
        'current': current_weather,
        'forecast': forecast_list,
    })

    return render(request, 'weather/index.html', {'context': context, 'city': city})
