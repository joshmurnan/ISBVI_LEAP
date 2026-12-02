import RPi.GPIO as GPIO
import time
from chars import string_to_symbol
from nemeth_braille_LaTeX import nemeth_to_latex

pin1 = 17
pin2 = 27
pin3 = 22
pin4 = 5
pin5 = 6
pin6 = 13
pin_space = 23

GPIO.setmode(GPIO.BCM)
GPIO.setup(pin1, GPIO.IN, pull_up_down=GPIO.PUD_UP)
GPIO.setup(pin2, GPIO.IN, pull_up_down=GPIO.PUD_UP)
GPIO.setup(pin3, GPIO.IN, pull_up_down=GPIO.PUD_UP)
GPIO.setup(pin4, GPIO.IN, pull_up_down=GPIO.PUD_UP)
GPIO.setup(pin5, GPIO.IN, pull_up_down=GPIO.PUD_UP)
GPIO.setup(pin6, GPIO.IN, pull_up_down=GPIO.PUD_UP)
GPIO.setup(pin_space, GPIO.IN, pull_up_down=GPIO.PUD_UP)

MATH = {""}


LETTERS = {"1000001" : "a", "1100001" : "b", "1001001" : "c", "1001101" : "d", "1000101" : "e", "1101001" : "f", "1101101" : "g",
           "1100101" : "h", "0101001" : "i", "0101101" : "j", "0001011" : "k", "1110001" : "l", "1011001" : "m", "1011101" : "n",
           "1010101" : "o", "1111001" : "p", "1111101" : "q", "1110101" : "r", "0111001" : "s", "0111101" : "t", "1010011" : "u",
           "1110011" : "v", "0101111" : "w", "1011011" : "x", "1011111" : "y", "1010111" : "z", "0000001" : " ", "1111111" : "quit"}

DEBOUNCE_MS = 20

key = ""

filepath = "test.txt"

#Takes in the string, and translates it to a letter.
def determine_input(letter):
    #Runs through LETTERS
    return_string = ""
    for i in LETTERS:
        if i == letter:
            return_string = LETTERS[i]
    return return_string




#Returns true if a button was pressed, otherwise false.
def determine_all_button_states():
    return_bool = False
    if GPIO.input(pin1) == False:
        return_bool = True
    elif GPIO.input(pin2) == False:
        return_bool = True
    elif GPIO.input(pin3) == False:
        return_bool = True
    elif GPIO.input(pin4) == False:
        return_bool = True
    elif GPIO.input(pin5) == False:
        return_bool = True
    elif GPIO.input(pin6) == False:
        return_bool = True
    elif GPIO.input(pin_space) == False:
        return_bool = True
    return return_bool




#Determines which buttons were pressed.
def pressed_buttons():
    btn_1_state = False
    btn_2_state = False
    btn_3_state = False
    btn_4_state = False
    btn_5_state = False
    btn_6_state = False
    btn_space_state = False
    
    #Give time for the first button to be held down.
    time.sleep(DEBOUNCE_MS / 1000)
    
    while(determine_all_button_states()):
        if GPIO.input(pin1) == False:
            btn_1_state = True
        if GPIO.input(pin2) == False:
            btn_2_state = True
        if GPIO.input(pin3) == False:
            btn_3_state = True
        if GPIO.input(pin4) == False:
            btn_4_state = True
        if GPIO.input(pin5) == False:
            btn_5_state = True
        if GPIO.input(pin6) == False:
            btn_6_state = True
        if GPIO.input(pin_space) == False:
            btn_space_state = True
    
    #Give time for the last button to be released.
    time.sleep(DEBOUNCE_MS / 1000)
    
    #Creates a string representing which buttons were pressed.
    letter = ""
    if btn_1_state:
        letter += "1"
    else:
        letter += "0"
    if btn_2_state:
        letter += "1"
    else:
        letter += "0"
    if btn_3_state:
        letter += "1"
    else:
        letter += "0"
    if btn_4_state:
        letter += "1"
    else:
        letter += "0"
    if btn_5_state:
        letter += "1"
    else:
        letter += "0"
    if btn_6_state:
        letter += "1"
    else:
        letter += "0"
    if btn_space_state:
        letter += ""
    else:
        letter = ""
    return letter


def main():
    try:
        braille_string = ""
        with open(filepath, "w") as f:
            while True:
                if determine_all_button_states():
                    key = string_to_symbol(pressed_buttons())
                    if key == "quit":
                        print("quit")
                        break
                    braille_string += key

            f.write(nemeth_to_latex(braille_string, True))
                    
    finally:
        GPIO.cleanup()

main()
