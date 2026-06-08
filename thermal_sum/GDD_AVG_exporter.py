import os
import numpy as np
import pandas as pd
from matplotlib import pyplot as plt
#Builds up the LTA GDD rum file for the period of interest:
# 1. it loops into the rum GDD generated
# 2. it builds up a single file and
# 3. calculate a new file with the long term average for the idregion per bin

temp_workspace = 'X:/dev/thermal_time_series/thermal_sum/data'
temp_workspace_output = temp_workspace + os.sep + 'output'
temp_workspace_output_rum = temp_workspace_output + os.sep + 'rum_files'

# concatenate the dataframe
tdfs = []

for fn in os.listdir(temp_workspace_output_rum):
    if fn[-7:] == 'GDD.csv':
        df = pd.read_csv(temp_workspace_output_rum + os.sep + fn)
        tdfs.append(df)
gdd_df = pd.concat(tdfs)
print(gdd_df)

gdd_df.drop(columns=['PX_COUNT', 'COVER', 'Unnamed: 0'], inplace=True)

lta_df = gdd_df.groupby(['IDREGION', 'BIN']).mean().reset_index()

df = lta_df.loc[lta_df['IDREGION'] == 'CH070']
lta_df.to_csv(temp_workspace_output_rum + os.sep + 'LTA_RUM_GDD.csv')


lta_df.loc[lta_df['IDREGION'] == 'CH070'].plot(x='BIN', y='RUM', kind='line',
                                                                   color='black', xlabel='GDD', label='LTA',
                                                                   ylabel='fAPAR', ylim=(0., 1.),
                                                                   title='fAPAR per GDD at dekad ')

plt.show()
plt.close()
