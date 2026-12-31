"""Funciones de jarviscli/plugins adaptadas a órdenes de Sora."""
from colorsys import rgb_to_hls, hls_to_rgb
import datetime
import decimal
import math

dec = decimal.Decimal
nato_alphabet = {
    'a': 'alfa',
    'b': 'bravo',
    'c': 'charlie',
    'd': 'delta',
    'e': 'echo',
    'f': 'foxtrot',
    'g': 'golf',
    'h': 'hotel',
    'i': 'india',
    'j': 'juliett',
    'k': 'kilo',
    'l': 'lima',
    'm': 'mike',
    'n': 'november',
    'o': 'oscar',
    'p': 'papa',
    'q': 'quebec',
    'r': 'romeo',
    's': 'sierra',
    't': 'tango',
    'u': 'uniform',
    'v': 'victor',
    'w': 'whiskey',
    'x': 'x-ray',
    'y': 'yankee',
    'z': 'zulu'
}


class morsecode:
    """
    morsecode is a morse code translator
    supports letters A-Z,a-z , numbers 0-9
    and "," "." "?" "/" "-" "(" ")"
    morse doesn't have a distinction between
    lower case and upper case characters
    so the program uses upper case characters for decoding
    when decoding use:
    "." for dot
    "-" for dash
    Letters are separated by spaces and words by "|"
    for instance .... . .-.. .-.. --- | -.-- --- ..-
    is hello you
    First you choose if you want to encode or decode a text.
    Second you enter the text.
    The program then shows the altered text.
    """
    morse_code = {
        'A': '.-', 'B': '-...',
        'C': '-.-.', 'D': '-..', 'E': '.',
        'F': '..-.', 'G': '--.', 'H': '....',
        'I': '..', 'J': '.---', 'K': '-.-',
        'L': '.-..', 'M': '--', 'N': '-.',
        'O': '---', 'P': '.--.', 'Q': '--.-',
        'R': '.-.', 'S': '...', 'T': '-',
        'U': '..-', 'V': '...-', 'W': '.--',
        'X': '-..-', 'Y': '-.--', 'Z': '--..',
        '1': '.----', '2': '..---', '3': '...--',
        '4': '....-', '5': '.....', '6': '-....',
        '7': '--...', '8': '---..', '9': '----.',
        '0': '-----', ',': '--..--', '.': '.-.-.-',
        '?': '..--..', '/': '-..-.', '-': '-....-',
        '(': '-.--.', ')': '-.--.-'
    }
    def encoder(self, text):
        encoded = ""
        capitalstext = text.upper()
        for letter in capitalstext:
            if letter != " ":
                # Changes the character with it's morse code equivalent
                encoded = encoded + self.morse_code[letter] + " "
            else:
                encoded = encoded + "| "

        return encoded

    def decoder(self, text):
        text += " "
        decoded = ""
        current = ""
        # if there is a space then it is either
        # the end of a word or the end of a letter
        for letter in text:

            if letter != " ":
                current += letter

            else:
                if current == "|":
                    decoded = decoded + " "
                else:

                    try:
                        # accessing the keys using their values
                        decoded += list(self.morse_code.keys()
                                        )[list(self.morse_code.values()
                                               ).index(current)]
                    except ValueError:
                        raise ValueError("Código Morse inválido")

                current = ''

        return decoded



def hex_to_rgb(hex_color):
    hex_color = hex_color.lstrip('#')
    return tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))

def rgb_to_hex(rgb_color):
    return '#%02x%02x%02x' % rgb_color

def rgb_to_hsl(r, g, b):
    r, g, b = r / 255.0, g / 255.0, b / 255.0
    h, l, s = rgb_to_hls(r, g, b)
    return int(h * 360), int(s * 100), int(l * 100)

def hsl_to_rgb(h, s, l):
    h, s, l = h / 360.0, s / 100.0, l / 100.0
    r, g, b = hls_to_rgb(h, l, s)
    return int(r * 255), int(g * 255), int(b * 255)

def position(now=None): 
   if now is None: 
      now = datetime.datetime.now()
   diff = now - datetime.datetime(2001, 1, 1)
   days = dec(diff.days) + (dec(diff.seconds) / dec(86400))
   lunations = dec("0.20439731") + (days * dec("0.03386319269"))
   return lunations % dec(1)

def phase_calculator(pos):
    index = (pos * dec(8)) + dec("0.5")
    index = math.floor(index)
    return index

def format_time(seconds):
    if seconds < 60:
        return f"{int(seconds)} s"
    elif seconds < 3600:
        return f"{int(seconds // 60)} min {int(seconds % 60)} s"
    elif seconds < 86400:
        hours = seconds // 3600
        minutes = (seconds % 3600) // 60
        return f"{int(hours)} h {int(minutes)} min"
    elif seconds < 604800:
        days = seconds // 86400
        hours = (seconds % 86400) // 3600
        return f"{int(days)} días {int(hours)} h"
    else:
        weeks = seconds // 604800
        days = (seconds % 604800) // 86400
        return f"{int(weeks)} semanas {int(days)} días"

def convert_to_megabytes(size, unit):
    if unit == "KB":
        size /= 1000
    elif unit == "GB":
        size *= 1000
    elif unit == "TB":
        size *= 1000 * 1000
    return size

def convert_input(u_input):
    upside_str = 'zʎxʍʌnʇsɹbdouɯןʞſıɥbɟǝpɔqɐ'
    normal_str = 'abcdefghijklmnopqrstuvwxyz'
    upside_str = upside_str[::-1]
    converter_dict = {a: b for a, b in zip(normal_str, upside_str)}
    result = ''
    for letter in u_input:
        result += converter_dict.get(letter, letter)
    return result[::-1]


def asteroides(dt):
    """NeoWs de Jarvis. Fecha ISO y clave pública de demostración de NASA por defecto."""
    import requests
    import os
    r = requests.get("https://api.nasa.gov/neo/rest/v1/feed",
                     params={"start_date":dt,"end_date":dt,"api_key":os.getenv("NASA_API_KEY") or "DEMO_KEY"},
                     timeout=(3,8), allow_redirects=False)
    r.raise_for_status()
    day = r.json()["near_earth_objects"]
    neos = day[dt]
    lineas = [f"Objetos cercanos a la Tierra el {dt} · {len(neos)}"]
    for objeto in neos[:20]:
        dato = objeto["close_approach_data"][0]
        distancia = float(dato["miss_distance"]["kilometers"])
        lineas.append(f"{objeto['name']} · {distancia:,.0f} km\n{objeto['nasa_jpl_url']}")
    return "\n".join(lineas)


def hackernews():
    """Lista de títulos del plugin HackerNews, usando el índice público de Algolia."""
    import requests
    response = requests.get("https://hn.algolia.com/api/v1/search", params={"tags":"front_page","hitsPerPage":12},
                            timeout=(3,7), allow_redirects=False)
    response.raise_for_status()
    titles = []
    for index, element in enumerate(response.json()["hits"], start=1):
        url = "https://news.ycombinator.com/item?id=" + str(int(element["objectID"]))
        titles.append("[{:>2}] {}\n{}".format(index, element["title"], url))
    return "\n".join(titles) or "No encontré titulares."
