import pandas as pd
import random

f_ABC = pd.read_csv("data/train/labels.csv")                #importing csv; label files
f_X = pd.read_csv("data/brand_x_examples/labels.csv")
random.seed(1)                          #set seed to maintain training and test labels as it is in first time

p = random.sample(list(f_ABC["recording_id"]), 3000)       #15% testing data [random]
q = random.sample(list(f_X["recording_id"]), 20)             #20/60 testing data [random]

check_ABC = f_ABC["recording_id"].isin(p)           #isin() checks (A, B, C Brand Labels); TRUE for testing rows
check_X = f_X["recording_id"].isin(q)               #checks (X Brand Labels); TRUE for testing rows
testABC = f_ABC[check_ABC]                      #testABC is a LIST with only TESTING DATASET
trainABC = f_ABC[~check_ABC]                #trainABC is a LIST with only TRAINING DATASET
testX = f_X[check_X]                            #similar for brand X
trainX = f_X[~check_X]
