import random

def ticksCounter(realCode, guessCode):      #func only for testing
    count = 0
    for i in range(6):
        if guessCode[i] == realCode[i]:
            count+=1
        else:
            break
    return count

def nextCodeGuess(dictOfGuessCodes):             #parameter: dictionary of all guessed codes, with ticks
    if len(dictOfGuessCodes) == 0:
        return "000000"                                 #code works on last key-value pair of dictionary only, while retaining th previous pairs.
    else:
        lastKey = list(dictOfGuessCodes)[-1]            
        lastValue = dictOfGuessCodes[lastKey]               #lastKey/ TICKS are considered to be integers (not strings; will use it further)
        startStr = lastKey[: lastValue]                         #string starts, slicing
        midStr = str(nextDigit(int(lastKey[lastValue])))      #changing the guess no. of string
        endStr = lastKey[lastValue+1 :]                         #string ends, slicing, as it is
        nextGuess = startStr + midStr + endStr                  #string join
        return nextGuess                            #returns: the next guess code; added to the same dict LATER with ticks from model
            
def nextDigit(a):               #func for choosing digit (read JOURNEY.md, why not used random)
    if a < 9:
        a += 1
    else:
        a = 0
    return a

def testSearcher(realCode):     #func only for testing
    guesses = 0
    dictOfGuessCodes = {}
    while(1):
        guess = nextCodeGuess(dictOfGuessCodes)         #first guesses a code as per above function, taking last pair of dictionary, most updated one
        ticks = ticksCounter(realCode, guess)           #counts ticks for the code wrt real code; here real code is considered to be given already for testing
        dictOfGuessCodes.update({guess : ticks})        #update dict with new code and corresponding tick count
        guesses += 1
        if ticksCounter(realCode, guess) == 6:
            return guesses                              #returns total guesses it took to find code; as per searching func only

if __name__ == "__main__":                             #this is only when checking, wont be executed while importing as library in final file 
    totalGuesses = 0
    for j in range(500):                                #arbitrary 500 safes taken for testing, changed to 100-1000 while testing
        safeCode = ""
        for i in range (6):
            z = random.randint(0, 9)
            safeCode += str(z)                              #for random 6 digit real safe code
        guesses = testSearcher(safeCode)
        print(f"{guesses} ")
        totalGuesses += guesses
    print(f"Average amount of guesses are: {totalGuesses/500}")         #intended to be close to 28 as said in task