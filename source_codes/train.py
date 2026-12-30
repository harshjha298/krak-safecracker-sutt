import pandas as pd
import random
from sklearn.model_selection import train_test_split        #only to split X dataset, since 60 is less: we use stratify

f_ABC = pd.read_csv("data/train/labels.csv")                #importing csv; label files
f_X = pd.read_csv("data/brand_x_examples/labels.csv")
random.seed(1)                          #set seed to maintain training and test labels as it is in first time

p = random.sample(list(f_ABC["recording_id"]), 3000)       #15% testing data chosen [random]
q = random.sample(list(f_X["recording_id"]), 20)             #20/60 testing data [random]

check_ABC = f_ABC["recording_id"].isin(p)           #isin() checks (A, B, C Brand Labels); TRUE for testing rows
# check_X = f_X["recording_id"].isin(q)               #checks (X Brand Labels); TRUE for testing rows
testABC = f_ABC[check_ABC]                      #testABC is a LIST with only TESTING DATASET
trainABC = f_ABC[~check_ABC]                #trainABC is a LIST with only TRAINING DATASET
# testX = f_X[check_X]                            #similar for brand X
# trainX = f_X[~check_X]

trainX, testX = train_test_split(                                         #only 60 clips, as a plain random split can be uneven. Stratify by tick count. 
    f_X, test_size=20, random_state=1, stratify=f_X["digits_correct"]      #theoretical probablity can't be equal to practical prob for less data
)                                                                             


'''
print(len(trainABC), len(testABC), len(trainX), len(testX))         #AI generated for testing purpose only
print(testX["digits_correct"].value_counts())
print(f_X["digits_correct"].value_counts())
'''