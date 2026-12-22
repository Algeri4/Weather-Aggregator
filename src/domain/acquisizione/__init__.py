from domain.acquisizione.base import AdattatoreMeteo, ErroreSorgenteMeteo
from domain.acquisizione.met_norway import MetNorwayAdapter
from domain.acquisizione.open_meteo import OpenMeteoAdapter
from domain.acquisizione.openweathermap import OpenWeatherMapAdapter
from domain.acquisizione.visual_crossing import VisualCrossingAdapter
from domain.acquisizione.weatherapi import WeatherApiAdapter

__all__ = [
    "AdattatoreMeteo",
    "ErroreSorgenteMeteo",
    "MetNorwayAdapter",
    "OpenMeteoAdapter",
    "OpenWeatherMapAdapter",
    "VisualCrossingAdapter",
    "WeatherApiAdapter",
]
