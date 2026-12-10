#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import cantera as ct
from shocktube import shocktube
import pandas as pd
import numpy as np
from pathlib import Path
import unittest


#%% Parameters

# allowed percentage deviation to pass test_shock_compression_measurement_data
# deviation comes from possibly using different models when post-processing 
# measurement data
dev_percent_meas_data = 0.5

# allowed percentage deviation to pass test_initial_pressures
# deviation is due to precision of solution
dev_percent = 1e-7


#%% required files

test_folder = Path(__file__).resolve().parent

# AramcoMech 3.0 chemical-kinetic model https://doi.org/10.1016/j.combustflame.2018.08.006
fpath_aramco = test_folder / 'Aramco_3.0_2018.yaml'

# data from https://doi.org/10.14279/depositonce-25308
fpath_data1 = test_folder / 'Measurement_information_25308.csv'
composition_entries_data1 = {'O2': 'vol% O2', 'CH3OCH3': 'vol% DME', 'N2': 'vol% N2', 'Ar': 'vol% Ar'}

# data from https://doi.org/10.14279/depositonce-25309
fpath_data2 = test_folder / 'Measurement_information_25309.csv'
composition_entries_data2 = {'O2': 'vol% O2', 'CH3OCH3': 'vol% DME', 'N2': 'vol% N2', 'H2O': 'vol% H2O'}

#%% test 

class test_shocktube(unittest.TestCase):

    # test shock_compression with pre-installed gri30
    def test_shock_compression_gri30(self):    
        
        gas = ct.Solution('gri30.yaml')
        gas.TPX = 293.15, ct.one_atm, 'O2:21,N2:79'
        stube = shocktube(testgas = gas)
        stube.shock_compression(Ws = 1000)
        
        res = [stube.T2, stube.P2, stube.T5, stube.P5, stube.up, stube.Wr, stube.testtime ] 
        
        check = [np.float64(740.205397675777), np.float64(991063.0120649607), 
               np.float64(1226.6382986906885), np.float64(4854964.027657015), 
               741.8466924992563, np.float64(379.246048871118),
               np.float64(0.002148401966362845)]
        
        for name, actual, expected in zip(('T2', 'P2', 'T5', 'P5', 'up', 'Wr', 'testtime'), res, check ):
            with self.subTest(quantity=name):
                self.assertLessEqual(abs((actual - expected)/expected), 1e-10)
    
    # test shock_compression with measurement data
    def test_shock_compression_measurement_data(self):
        
        gas = ct.Solution(fpath_aramco)
    
        for file, comp in zip( (fpath_data1, fpath_data2), (composition_entries_data1, composition_entries_data2)):
            data = pd.read_csv(file, index_col=0)
    
            for i, row in data.iterrows():
   
                gas.TPX = row['T1/K'], row['P1/bar']*1e5, {s:(0 if np.isnan( row[comp[s]] ) else row[comp[s]])for s in comp}             
    
                stube = shocktube(testgas=gas)
                stube.shock_compression(Ws=row['Ws/m/s'])
    
                with self.subTest(file=file, row_index=i):
                    self.assertTrue(
                        abs((stube.T5 - row['T5/K'])/row['T5/K']*100) < dev_percent_meas_data,
                        f"T5 mismatch: calculated={stube.T5}, expected={row['T5/K']}",
                    )
                    self.assertTrue(
                        abs((stube.P5/1e5 - row['P5/bar'])/row['P5/bar']*100) < dev_percent_meas_data,
                        f"P5 mismatch: calculated={stube.P5 / 1e5}, "
                        f"expected={row['P5/bar']}",
                    )


    def test_initial_pressures(self):
        
        gas = ct.Solution(fpath_aramco)
        pc = lambda Ms: 0.9*Ms**4 # performance curve
        driver = {'T':293.15, 'heat capacity ratio':1.6666666666666665, 'molar mass':  4.0026} # driver gas
    
        for file, comp in zip( (fpath_data1, fpath_data2), (composition_entries_data1, composition_entries_data2)):
            data = pd.read_csv(file, index_col=0)
    
            for i, row in data.iterrows():
   
                # calculate state behind reflected shock for reference  
                initial_state = ( row['T1/K'], row['P1/bar']*1e5, {s:(0 if np.isnan( row[comp[s]] ) else row[comp[s]])for s in comp}  )
                gas.TPX = initial_state    
                stube = shocktube(testgas=gas)
                stube.shock_compression(Ws=row['Ws/m/s']) # this function is tested in test_shock_compression_measurement_data anyways
                
                P1_check = stube.P1
                P5_check = stube.P5
                T5_check = stube.T5
                
                # check performance curve calculation method
                gas.TPX = initial_state
                stube.insert_testgas(gas)
                p1, p4 = stube.initial_pressures_for_test_state(T5_check, P5_check, pc=pc)   
                
                with self.subTest(file=file, row_index=i, test='Performance Curve'):
                    self.assertTrue(
                        abs((stube.T5 - T5_check)/T5_check*100) < dev_percent,
                        f"T5 mismatch: calculated={stube.T5}, expected={T5_check}",
                    )
                    self.assertTrue(
                        abs((stube.P5 - P5_check)/P5_check*100) < dev_percent,
                        f"P5 mismatch: calculated={stube.P5}, expected={P5_check}",
                    )
                    self.assertTrue(
                        abs((stube.P1 - P1_check)/P1_check*100) < dev_percent,
                        f"P1 mismatch: calculated={stube.P1}, expected={P1_check}",
                    )
        
                # check driver gas calculation method
                gas.TPX = initial_state
                stube.insert_testgas(gas)
                p1, p4 = stube.initial_pressures_for_test_state(T5_check, P5_check, drivergas = driver)
                
                with self.subTest(file=file, row_index=i, test='Driver Gas'):
                    self.assertTrue(
                        abs((stube.T5 - T5_check)/T5_check*100) < dev_percent,
                        f"T5 mismatch: calculated={stube.T5}, expected={T5_check}",
                    )
                    self.assertTrue(
                        abs((stube.P5 - P5_check)/P5_check*100) < dev_percent,
                        f"P5 mismatch: calculated={stube.P5}, expected={P5_check}",
                    )
                    self.assertTrue(
                        abs((stube.P1 - P1_check)/P1_check*100) < dev_percent,
                        f"P1 mismatch: calculated={stube.P1}, expected={P1_check}",
                    )
        

if __name__ == "__main__":
    unittest.main()
