##@package globecast This module is the geodetic library for the GLOBECAST 3 - MARSOP4 project.
#
#In the API you could find all definitions for Spatial Reference Systems (SRS) involved and correlated transformations formulas.
#
#The idea is to make the library methods callable by clients in a almost agnostic mode: you need only the project window abbreviation (i.e. 'RUK' or 'CHN').
#
#Required modules:
#
#-> GDAL 1.11.0 or above
#
#-> osgeo 1.11.0 or above
#@author Lorenzo Panarello
#@version 0.1
#
##@mainpage notitle
#@section intro Introduction
#As a part of the whole spatial framework implementation project, some Python API libraries and automation tools was developed.
#@n
#These collections of objects provided methods for creating and managing almost all basic spatial datasets, both raster and vectors, used to build up GLOBECAST database.
#
#The source tree is the following:
#
#   GLOBECAST
#@n
#&emsp;&emsp;&emsp;&emsp;&emsp;&nbsp;           |
#@n
#&emsp;&emsp;&emsp;&emsp;&emsp;&nbsp;            ------ tools
#@n
#&emsp;&emsp;&emsp;&emsp;&emsp;&nbsp;           |
#@n
#&emsp;&emsp;&emsp;&emsp;&emsp;&nbsp;            ------ docs
#@n
#&emsp;&emsp;&emsp;&emsp;&emsp;&nbsp;&emsp;&emsp;&emsp;&emsp;                  |
#@n
#&emsp;&emsp;&emsp;&emsp;&emsp;&nbsp;&emsp;&emsp;&emsp;&emsp;                  ------ out
#@n
#@n
#Dependencies for singular objects are outlined in the classes documentation.
#
#@n
#There are two different API packages in the main directory:
#@n
#1. @ref globecast_geodesy that is a class for playing with specific Spatial Reference Systems (SRS) chosen for project Windows regions, including from and to conversion tools
#2. @ref rum_utility that is a collection of methods useful for building Regional UnMixed files and Area Fractional Index raster datasets.
#
#The API have to be imported in other python modules in order to use their methods. Specific examples are reported in the functions documentation.
#@n
#In the tools directory there are some modules using the two API libraries to perform the spatial datasets needed. Tools are developed for internal use
#@n but are good examples how it is possible to use API's methods:
#@n
#1. @ref grid_generator is a tool to generate reference grids for the different GLOBECAST Windows ( using @ref globecast_geodesy )
#2. @ref afi_builder is a tool to generate AFI raster datasets in geotiff format ( using @ref rum_utility )
#3. @ref build_window_aggregation_areas this command line tool performs intersections among GRID, REGIONS and LANDCOVER themes for GLOBECAST windows. (using @ref globecast_geodesy and arcpy - ArcGIS 10.x)
#4. @ref rum_builder is a tool to generate RUM files.
#
#All documentation html files stay in docs/out. They are automatically generated from code comments inline
#

import os
from math import *
import subprocess

from osgeo import ogr
from osgeo import osr
from osgeo import gdal

__author__ = 'Lorenzo Panarello'
__name__ = 'globecast_geodesy'
__version__ = '0.1'

##This is the main class
class Geodesy(object):

    ##The object constructor: here are initialized dictionaries for Windows and SRS definitions.
    #
    # At the moment window name abbreviations included in the windows dict are:
    #@n
    #-> EUR (Europe)
    #@n
    # -> CHN (China)
    #@n
    # -> IND (india)
    #@n
    # -> RUK (Russia and Kazakhstan)
    #@n
    # -> SAM (South America)
    #@n
    # -> GLO1 (global window 0.250 dd)
    #@n
    # -> GLO2 (global window 0.125 dd)
    #
    #@code
    #Example:
    #from globecast_geodesy import Geodesy
    #myGeod = Geodesy()
    #@endcode
    def __init__(self):

        #Private initializations of custom srs for using with GDAL/OGR
        self._srs_eu_lambert_azimuthal_equal_area = osr.SpatialReference()
        self._srs_eu_lambert_azimuthal_equal_area.SetProjCS('Europe_Lambert_Azimuthal_Equal_Area')
        self._srs_eu_lambert_azimuthal_equal_area.SetGeocCS('GRS80')
        self._srs_eu_lambert_azimuthal_equal_area.SetLAEA(52.0, 10.0, 4321000.0, 3210000.0)

        self._srs_ruk_albers_conical_equal_area = osr.SpatialReference()
        self._srs_ruk_albers_conical_equal_area.SetProjCS('Ruk_Albers_Conic_Equal_Area')
        self._srs_ruk_albers_conical_equal_area.SetGeocCS('WGS84')
        self._srs_ruk_albers_conical_equal_area.SetACEA(43.5, 59.5, 51.5, 64.0, 2814380.112486589200, 1229373.3274517737)

        self._srs_chn_lambert_azimuthal_equal_area = osr.SpatialReference()
        self._srs_chn_lambert_azimuthal_equal_area.SetProjCS('China_Lambert_Azimuthal_Equal_Area')
        self._srs_chn_lambert_azimuthal_equal_area.SetGeocCS('GRS80')
        self._srs_chn_lambert_azimuthal_equal_area.SetLAEA(36.0, 109.0, 3117279.183952875, 2137994.812162575)

        self._srs_ind_lambert_azimuthal_equal_area = osr.SpatialReference()
        self._srs_ind_lambert_azimuthal_equal_area.SetProjCS('India_Lambert_Azimuthal_Equal_Area')
        self._srs_ind_lambert_azimuthal_equal_area.SetGeocCS('GRS80')
        self._srs_ind_lambert_azimuthal_equal_area.SetLAEA(22.0, 79.00, 1453707.3103751827, 1824004.15549416673719883)

        self._srs_sam_lambert_azimuthal_equal_area = osr.SpatialReference()
        self._srs_sam_lambert_azimuthal_equal_area.SetProjCS('Sam_Lambert_Azimuthal_Equal_Area')
        self._srs_sam_lambert_azimuthal_equal_area.SetGeocCS('GRS80')
        self._srs_sam_lambert_azimuthal_equal_area.SetLAEA(-15.00, -58.00, 1906640.3146282395, 3044889.4251455967)

        self._srs_osr_dict = {'RUK': self._srs_ruk_albers_conical_equal_area,
                              'CHN': self._srs_chn_lambert_azimuthal_equal_area,
                              'IND': self._srs_ind_lambert_azimuthal_equal_area,
                              'SAM': self._srs_sam_lambert_azimuthal_equal_area,
                              'EUR': self._srs_eu_lambert_azimuthal_equal_area
                              }

        ##@var _windows_list The project windows dict: _bounds and custom SRS name adopted
        self._windows_list = {
            'EUR': {'bl': (-15.00, 28.00), 'tr': (60.00, 72.00), 'srs': 'Europe_Lambert_Azimuthal_Equal_Area'},
            'EUR_RS_WGS': {'bl': (-38.004464262995, 21.995535705805), 'tr': (75.004464326515, 72.504464285315),
                           'srs': 'GCS_WGS84'},
            'EUR_RS_PRJ': {'bl': (2275000, 765000), 'tr': (7682000, 5415000),
                           'srs': 'Europe_Lambert_Azimuthal_Equal_Area'},
            #'CHN': {'bl': (89.00, 17.00), 'tr': (135.00, 55.00), 'srs': 'China_Lambert_Azimuthal_Equal_Area'},
            'CHN': {'bl': (80.0, 15.00), 'tr': (128.00, 55.00), 'srs': 'China_Lambert_Azimuthal_Equal_Area'},
            #'CHN': {'bl': (70.0, 15.00), 'tr': (135.00, 55.00), 'srs': 'China_Lambert_Azimuthal_Equal_Area'},
            # China modified _bounds=[(80.0, 15.00), (128.00, 55.00)]
            'IND': {'bl': (66.00, 5.00), 'tr': (99.00, 34.00), 'srs': 'India_Lambert_Azimuthal_Equal_Area'},
            'SAM': {'bl': (-75.00, -42.00), 'tr': (-34.00, 6.00), 'srs': 'Sam_Lambert_Azimuthal_Equal_Area'},
            'RUK': {'bl': (26.00, 40.00), 'tr': (102.00, 63.00), 'srs': 'Ruk_Albers_Conic_Equal_Area'},
            # Ruk modified _bounds=[(33.0, 35.0), (102.0, 63.0)]
            'GLO1': {'bl': (-180.0, -50.0), 'tr': (180.00, 78.00), 'srs': 'GCS_WGS84'},
            'GLO2': {'bl': (-180.0, -50.0), 'tr': (180.00, 78.00), 'srs': 'GCS_WGS84'}}

        ##@var remote sensing windows list. The project windows dict: _bounds and custom SRS name adopted
        self._rs_windows_list = {
            'EUR': {'bl': (-15.00, 28.00), 'tr': (60.00, 72.00), 'srs': 'Europe_Lambert_Azimuthal_Equal_Area'},
            'EUR_RS_WGS': {'bl': (-38.004464262995, 21.995535705805), 'tr': (75.004464326515, 72.504464285315), 'srs': 'GCS_WGS84'},
            'EUR_RS_PRJ': {'bl': (2275000, 765000), 'tr': (7682000, 5415000), 'srs': 'Europe_Lambert_Azimuthal_Equal_Area'},
            'CHN': {'bl': (70.0, 15.00), 'tr': (135.00, 55.00), 'srs': 'China_Lambert_Azimuthal_Equal_Area'},
            #'CHN': {'bl': (62.0, 13.00), 'tr': (141.00, 58.00), 'srs': 'China_Lambert_Azimuthal_Equal_Area'}, GIO EXTENT
            'IND': {'bl': (66.0044641, 4.99553572393), 'tr': (99.0044641053, 34.0044643), 'srs': 'India_Lambert_Azimuthal_Equal_Area'},
            'SAM': {'bl': (-75.00, -42.00), 'tr': (-34.00, 6.00), 'srs': 'Sam_Lambert_Azimuthal_Equal_Area'},
            'RUK': {'bl': (26.00, 40.00), 'tr': (102.00, 63.00), 'srs': 'Ruk_Albers_Conic_Equal_Area'},
            # Ruk modified _bounds=[(33.0, 35.0), (102.0, 63.0)]
            'GLO1': {'bl': (-180.0, -50.0), 'tr': (180.00, 78.00), 'srs': 'GCS_WGS84'},
            'GLO2': {'bl': (-180.0, -50.0), 'tr': (180.00, 78.00), 'srs': 'GCS_WGS84'}}

        ##@var _srs_params_dict The custom parameters used to define the projection
        self._srs_params_dict = {
            'Europe_Lambert_Azimuthal_Equal_Area': {'spheroid': 'GRS_1980', 'lambda0': 10.00, 'fi0': 52.00,
                                                   'FE': 4321000.0, 'FN': 3210000.0,
                                                   'prj_equations': 'Lambert Azimuthal Equal Area'},
            #'China_Lambert_Azimuthal_Equal_Area': {'spheroid': 'GRS_1980', 'lambda0': 109.00, 'fi0': 36.00, 'FE': 2140850.171592874918, 'FN': 1900715.60869257478, 'prj_equations': 'Lambert Azimuthal Equal Area'}, \
            'China_Lambert_Azimuthal_Equal_Area': {'spheroid': 'GRS_1980', 'lambda0': 109.00, 'fi0': 36.00,
                                                   'FE': 3117279.183952875, 'FN': 2137994.812162575,
                                                   'prj_equations': 'Lambert Azimuthal Equal Area'},
            'India_Lambert_Azimuthal_Equal_Area': {'spheroid': 'GRS_1980', 'lambda0': 79.00, 'fi0': 22.00,
                                                   'FE': 1453707.3103751827, 'FN': 1824004.15549416673719883,
                                                   'prj_equations': 'Lambert Azimuthal Equal Area'},
            'Sam_Lambert_Azimuthal_Equal_Area': {'spheroid': 'GRS_1980', 'lambda0': -58.00, 'fi0': -15.00,
                                                 'FE': 1906640.3146282395, 'FN': 3044889.4251455967,
                                                 'prj_equations': 'Lambert Azimuthal Equal Area'},
            #'Ruk_Albers_Conic_Equal_Area': {'spheroid': 'WGS84', 'lambda0': 64.0, 'fi0': 51.5, 'fi1': 43.5, 'fi2': 59.5, 'Ef': 3130122.9813785893, 'Nf': 459370.1078107737, 'prj_equations': 'Albers Equal Area'}}
            'Ruk_Albers_Conic_Equal_Area': {'spheroid': 'WGS84', 'lambda0': 64.0, 'fi0': 51.5, 'fi1': 43.5, 'fi2': 59.5,
                                            'Ef': 2814380.1124865892, 'Nf': 1229373.3274517737,
                                            'prj_equations': 'Albers Equal Area'},
            'GCS_WGS84': {'spheroid': 'WGS84', 'prj_equations': ''}}
        ##@var _spheroids_dict Spheroid geodetic parameters
        self._spheroids_dict = {
            'WGS84': {'a': 6378137.0, '1/f': 298.257223563, 'e': 0.081819191, 'e2': 0.006694380015894481},
            'GRS_1980': {'a': 6378137.0, '1/f': 298.2572221, 'e': 0.081819191, 'e2': 0.006694380015894481},
            'KRASSOWSKI 1940': {'a': 6378245.0, '1/f': 298.30000316622187, 'e': 0.0818133335834678,
                                'e2': 0.0066934215520398155},
            'EVEREST 1956': {'a': 6377301.243, '1/f': 300.8016947773539, 'e': 0.08147298168875934,
                             'e2': 0.006637846745256864},
            }
        ##@var _srs_ogcwkt_dict definitions of SRS in OGC Well Known Text (proj4 compliant)
        self._srs_ogcwkt_dict = dict(China_Lambert_Azimuthal_Equal_Area='PROJCS["ETRS_1989_LAEA_CHINA",GEOGCS["GCS_ETRS_1989",DATUM["D_ETRS_1989",SPHEROID["GRS_1980",6378137.0,298.257222101]],\
        PRIMEM["Greenwich",0.0],UNIT["Degree",0.0174532925199433]],PROJECTION["Lambert_Azimuthal_Equal_Area"],PARAMETER["False_Easting", 3117279.183952875],PARAMETER["False_Northing",2137994.812162575]\
        ,PARAMETER["Central_Meridian",109.0],PARAMETER["Latitude_Of_Origin",36.0],UNIT["Meter",1.0]]',
                                     India_Lambert_Azimuthal_Equal_Area='PROJCS["ETRS_1989_LAEA_INDIA",GEOGCS["GCS_ETRS_1989",DATUM["D_ETRS_1989",SPHEROID["GRS_1980",6378137.0,298.257222101]],\
        PRIMEM["Greenwich",0.0],UNIT["Degree",0.0174532925199433]],PROJECTION["Lambert_Azimuthal_Equal_Area"],PARAMETER["False_Easting",1453707.3103751827],PARAMETER["False_Northing",1824004.15549416673719883]\
        ,PARAMETER["Central_Meridian",79.0],PARAMETER["Latitude_Of_Origin",22.0],UNIT["Meter",1.0]]',
                                     Sam_Lambert_Azimuthal_Equal_Area='PROJCS["ETRS_1989_LAEA_SAM",GEOGCS["GCS_ETRS_1989",DATUM["D_ETRS_1989",SPHEROID["GRS_1980",6378137.0,298.257222101]],\
        PRIMEM["Greenwich",0.0],UNIT["Degree",0.0174532925199433]],PROJECTION["Lambert_Azimuthal_Equal_Area"],PARAMETER["False_Easting",1906640.3146282395],PARAMETER["False_Northing",3044889.4251455967]\
        ,PARAMETER["Central_Meridian",-58.0],PARAMETER["Latitude_Of_Origin",-15.0],UNIT["Meter",1.0]]',
                                     Ruk_Albers_Conic_Equal_Area='PROJCS["Albers_Equal_Area_Conic_RUK",GEOGCS["WGS 84",DATUM["World Geodetic System 1984",SPHEROID["WGS 84",6378137.0,298.257223563,AUTHORITY["EPSG","7030"]],\
        AUTHORITY["EPSG","6326"]],PRIMEM["Greenwich",0.0,AUTHORITY["EPSG","8901"]],UNIT["degree",0.017453292519943295],AXIS["Geodetic latitude",NORTH],AXIS["Geodetic longitude",EAST],\
        AUTHORITY["EPSG","4326"]],PROJECTION["Albers_Conic_Equal_Area",AUTHORITY["EPSG","9822"]],PARAMETER["central_meridian",64.0],PARAMETER["latitude_of_origin",51.5],\
        PARAMETER["standard_parallel_1",43.5],PARAMETER["false_easting",2814380.1124865892],PARAMETER["false_northing",1229373.3274517737],PARAMETER["standard_parallel_2",59.5],\
        UNIT["Meter",1.0],AXIS["Easting",EAST],AXIS["Northing",NORTH],AUTHORITY["EPSG","45556"]]',
                                     GCS_WGS84='GEOGCS["WGS 84",DATUM["WGS_1984",SPHEROID["WGS 84",6378137,298.257223563,AUTHORITY["EPSG","7030"]],AUTHORITY["EPSG","6326"]],PRIMEM["Greenwich",0,AUTHORITY["EPSG","8901"]],\
        UNIT["degree",0.01745329251994328,AUTHORITY["EPSG","9122"]],AUTHORITY["EPSG","4326"]]',
                                     Europe_Lambert_Azimuthal_Equal_Area= 'PROJCS["ETRS89 / ETRS-LAEA",GEOGCS["ETRS89",DATUM["European_Terrestrial_Reference_System_1989",\
                                     SPHEROID["GRS 1980",6378137,298.257222101,AUTHORITY["EPSG","7019"]],AUTHORITY["EPSG","6258"]],\
                                     PRIMEM["Greenwich",0,AUTHORITY["EPSG","8901"]],UNIT["degree",0.01745329251994328,AUTHORITY["EPSG","9122"]],\
                                     AUTHORITY["EPSG","4258"]],UNIT["metre",1,AUTHORITY["EPSG","9001"]],PROJECTION["Lambert_Azimuthal_Equal_Area"],\
                                     PARAMETER["latitude_of_center",52],PARAMETER["longitude_of_center",10],\
                                     PARAMETER["false_easting",4321000],PARAMETER["false_northing",3210000],AUTHORITY["EPSG","3035"],AXIS["X",EAST],AXIS["Y",NORTH]]')

        self._wdw_custom_dist_coefficient = {'CHN': 11.7651773000, 'IND': 11.7651773000, 'SAM': 11.7651773000,
                                             'RUK': 11.76517999996, 'EUR': 1.0, 'EUR_PRJ': 1.0, 'EUR_RS_WGS': 1.0}


    ##This function is the wrapper called by clients to project in the window srs a couple of geographical coordinates
    #@param lon The longitude of a point expressed in decimal degrees (at least 5 decimal places to obtain a good precision)
    #@param lat The latitude of a point expressed in decimal degrees (at least 5 decimal places to obtain a good precision)
    #@param wdw_name The project window name as defined in windows dictionary
    #@return A tuple defining coordinates x,y of a point
    #@code
    #Example:
    #from globecast_geodesy import Geodesy
    #myGeod = Geodesy()
    #projected_point = myGeod.latlong2proj(87.0, 49.0, 'RUK')
    #print str(projected_point[0], projected_point[1])
    #@endcode
    def latlong2proj(self, lon, lat, wdw_name):

        #wrapper for maintaining agnostic the cliet calls
        if wdw_name in self._windows_list:
            if self._srs_params_dict[self._windows_list[wdw_name]['srs']]['prj_equations'] == 'Lambert Azimuthal Equal Area':

                ret_point = self._latlong2laea(lon, lat, wdw_name)

            elif self._srs_params_dict[self._windows_list[wdw_name]['srs']]['prj_equations'] == 'Albers Equal Area':

                ret_point = self._latlong2aeac(lon, lat, wdw_name)

            elif self._srs_params_dict[self._windows_list[wdw_name]['srs']]['prj_equations'] == '':

                ret_point = [lon, lat]

            return ret_point[0], ret_point[1]

        else:
            exit()
            # print 'Error: window not in list'

    ##This function is the wrapper called by clients to get back in the geographical srs a couple of projected coordinates
    #@param x_coord The longitude of a point expressed in meters
    #@param y_coord The latitude of a point expressed in meters
    #@param wdw_name The project window name as defined in windows dictionary
    #@return A tuple defining coordinates lon, lat of a point
    #@code
    #Example:
    #from globecast_geodesy import Geodesy
    #myGeod = Geodesy()
    #point_latlon = myGeod.proj2latlong(<x_coord>, <y_coord, 'RUK')
    #print str(point_latlon[0], point_latlon[1])
    #@endcode
    def proj2latlong(self, x_coord, y_coord, wdw_name):

        #wrapper for maintaining agnostic the cliet calls

        if wdw_name in self._windows_list:
            if self._srs_params_dict[self._windows_list[wdw_name]['srs']]['prj_equations'] == 'Lambert Azimuthal Equal Area':
                ret_point = self._laea2latlong(x_coord, y_coord, wdw_name)
            elif self._srs_params_dict[self._windows_list[wdw_name]['srs']]['prj_equations'] == 'Albers Equal Area':
                ret_point = self._aeac2latlong(x_coord, y_coord, wdw_name)

            return ret_point[0], ret_point[1]

        else:
            # print 'Error: window not in list'
            return -1
    
    def _latlong2aeac(self, lon, lat, wdw_name):

        f = 1 / self._spheroids_dict[self._srs_params_dict[self._windows_list[wdw_name]['srs']]['spheroid']]['1/f']
        #e = self._spheroids_dict[self._srs_params_dict[self._windows_list[wdw_name]['srs']]['spheroid']]['e']
        a = self._spheroids_dict[self._srs_params_dict[self._windows_list[wdw_name]['srs']]['spheroid']]['a']
        es = 2 * f - pow(f, 2)
        e = sqrt(es)
        Ef = self._srs_params_dict[self._windows_list[wdw_name]['srs']]['Ef']
        Nf = self._srs_params_dict[self._windows_list[wdw_name]['srs']]['Nf']
        #given a lon/lat point returns a tuple of cartesian coordinates in Albers Equal Area Conic projection

        lon_rad = radians(lon)
        lat_rad = radians(lat)
        fi0_rad = radians(self._srs_params_dict[self._windows_list[wdw_name]['srs']]['fi0'])
        fi1_rad = radians(self._srs_params_dict[self._windows_list[wdw_name]['srs']]['fi1'])
        fi2_rad = radians(self._srs_params_dict[self._windows_list[wdw_name]['srs']]['fi2'])
        lambda0_rad = radians(self._srs_params_dict[self._windows_list[wdw_name]['srs']]['lambda0'])

        m1 = cos(fi1_rad) / sqrt(1 - (es * (sin(fi1_rad) * sin(fi1_rad))))
        m2 = cos(fi2_rad) / sqrt(1 - (es * (sin(fi2_rad) * sin(fi2_rad))))

        def _calc_q(phi, e):
            esp = e * sin(phi)
            q = (1 - e * e) * (sin(phi) / (1 - esp * esp) - (1 / (2 * e)) * log((1 - esp) / (1 + esp)))
            return q

        q = _calc_q(lat_rad, e)
        q0 = _calc_q(fi0_rad, e)
        q1 = _calc_q(fi1_rad, e)
        q2 = _calc_q(fi2_rad, e)

        n = (m1 * m1 - m2 * m2) / (q2 - q1)

        C = m1 * m1 + n * q1
        rho0 = a * sqrt(C - n * q0) / n
        rho = a * sqrt(C - n * q) / n
        delta = n * (lon_rad - lambda0_rad)

        x_coord = Ef + rho * sin(delta)
        y_coord = Nf + rho0 - rho * cos(delta)

        return x_coord, y_coord

    
    def _aeac2latlong(self, x_coord, y_coord, wdw_name):

        f = 1 / self._spheroids_dict[self._srs_params_dict[self._windows_list[wdw_name]['srs']]['spheroid']]['1/f']
        #e = self._spheroids_dict[self._srs_params_dict[self._windows_list[wdw_name]['srs']]['spheroid']]['e']
        a = self._spheroids_dict[self._srs_params_dict[self._windows_list[wdw_name]['srs']]['spheroid']]['a']
        es = 2 * f - pow(f, 2)
        e = sqrt(es)
        E = x_coord - self._srs_params_dict[self._windows_list[wdw_name]['srs']]['Ef']
        N = y_coord - self._srs_params_dict[self._windows_list[wdw_name]['srs']]['Nf']

        def _solve_iter_lat(q, e, init):
            i = 0
            phi = init
            esp = e * sin(phi)
            newphi = phi + (1 - esp * esp) * (1 - esp * esp) / (2 * cos(phi)) * (
                q / (1 - e * e) - sin(phi) / (1 - esp * esp) + log((1 - esp) / (1 + esp)) / (2 * e))
            while fabs(newphi - phi) > 0.00000001 and i < 10:
                i = i + 1
                phi = newphi
                newphi = phi + (1 - esp * esp) * (1 - esp * esp) / (2 * cos(phi)) * (
                    q / (1 - e * e) - sin(phi) / (1 - esp * esp) + log((1 - esp) / (1 + esp)) / (2 * e))

            return newphi

        fi0_rad = radians(self._srs_params_dict[self._windows_list[wdw_name]['srs']]['fi0'])
        fi1_rad = radians(self._srs_params_dict[self._windows_list[wdw_name]['srs']]['fi1'])
        fi2_rad = radians(self._srs_params_dict[self._windows_list[wdw_name]['srs']]['fi2'])
        lambda0_rad = radians(self._srs_params_dict[self._windows_list[wdw_name]['srs']]['lambda0'])

        m1 = cos(fi1_rad) / sqrt(1 - (es * (sin(fi1_rad) * sin(fi1_rad))))
        m2 = cos(fi2_rad) / sqrt(1 - (es * (sin(fi2_rad) * sin(fi2_rad))))

        def _calc_q(phi, e):

            esp = e * sin(phi)
            q = (1 - e * e) * (sin(phi) / (1 - esp * esp) - (1 / (2 * e)) * log((1 - esp) / (1 + esp)))
            return q

        q0 = _calc_q(fi0_rad, e)
        q1 = _calc_q(fi1_rad, e)
        q2 = _calc_q(fi2_rad, e)

        n = (m1 * m1 - m2 * m2) / (q2 - q1)

        if n < 0:
            adj = -1
        else:
            adj = 1

        C = m1 * m1 + n * q1
        rho0 = a * sqrt(C - n * q0) / n
        theta = atan(adj * E / (adj * rho0 - adj * N))
        rho = sqrt(E * E + (rho0 - N) * (rho0 - N))
        qPrimo = (C - (rho * rho * n * n / (a * a))) / n

        #init = asin(qPrimo/2)
        #lat_rad = _solve_iter_lat(qPrimo, e, init)

        BetaPrimo = asin(qPrimo / (1 - (((1 - es) / (2 * e)) * log((1 - e) / (1 + e)))))
        lat_rad = BetaPrimo + (self._wdw_custom_dist_coefficient[wdw_name] * (
            pow(e, 3) / 3 + (31 * pow(e, 4)) / 180 + (517 * pow(e, 6)) / 5040) * sin(2 * BetaPrimo)) + (
                      ((23 * pow(e, 4)) / 360 + (251 * pow(e, 6)) / 3780) * sin(4 * BetaPrimo)) + (
                      ((761 * pow(e, 6)) / 45360) * sin(6 * BetaPrimo))

        lon_rad = lambda0_rad + (theta / n)
        lat = degrees(lat_rad)
        lon = degrees(lon_rad)
        return lon, lat

    
    def _latlong2laea(self, long, lat, wdw_name):

        f = 1 / self._spheroids_dict[self._srs_params_dict[self._windows_list[wdw_name]['srs']]['spheroid']]['1/f']
        e = self._spheroids_dict[self._srs_params_dict[self._windows_list[wdw_name]['srs']]['spheroid']]['e']
        a = self._spheroids_dict[self._srs_params_dict[self._windows_list[wdw_name]['srs']]['spheroid']]['a']
        es = 2 * f - pow(f, 2)
        #given a lon/lat point returns a tuple of cartesian coordinates in China Lamberta Azimuthal Equal Area projections

        e = self._spheroids_dict[self._srs_params_dict[self._windows_list[wdw_name]['srs']]['spheroid']]['e']
        lon_rad = round(radians(long), 9)
        lat_rad = round(radians(lat), 9)
        fi0_rad = round(radians(self._srs_params_dict[self._windows_list[wdw_name]['srs']]['fi0']), 9)
        lambda0_rad = round(radians(self._srs_params_dict[self._windows_list[wdw_name]['srs']]['lambda0']), 9)


        qp = (1 - es) * ((1 / (1 - pow(e, 2))) -
                         ((1 / (2 * e)) * log((1 - e) / (1 + e))))
        q0 = (1 - es) * ((sin(fi0_rad) / (1 - (pow(e, 2) * pow(sin(fi0_rad), 2)))) -
                         ((1 / (2 * e)) * log((1 - (e * sin(fi0_rad))) / (1 + (e * sin(fi0_rad))))))
        q = (1 - es) * (((sin(lat_rad)) / (1 - (pow(e, 2) * pow(sin(lat_rad), 2)))) -
                        ((1 / (2 * e)) * log((1 - (e * sin(lat_rad))) / (1 + (e * sin(lat_rad))))))
        beta0 = asin(q0 / qp)
        beta = asin(q / qp)
        Rq = a * pow((qp / 2), 0.5)
        D = a * (cos(fi0_rad) / (pow((1 - (pow(e, 2) * pow(sin(fi0_rad), 2))), 0.5))) / (
            Rq * cos(beta0))
        B = Rq * pow((2 / (
            1 + (sin(beta0) * sin(beta)) + (cos(beta0) * cos(beta) * cos(lon_rad - lambda0_rad)))), 0.5)

        x_coord = self._srs_params_dict[self._windows_list[wdw_name]['srs']]['FE'] + (
            (B * D) * (cos(beta) * sin(lon_rad - lambda0_rad)))
        y_coord = self._srs_params_dict[self._windows_list[wdw_name]['srs']]['FN'] + ((B / D) * (
            (cos(beta0) * sin(beta)) - (sin(beta0) * cos(beta) * cos(lon_rad - lambda0_rad))))

        return x_coord, y_coord

    
    def _laea2latlong(self, x_coord, y_coord, wdw_name):

        f = 1 / self._spheroids_dict[self._srs_params_dict[self._windows_list[wdw_name]['srs']]['spheroid']]['1/f']
        e = self._spheroids_dict[self._srs_params_dict[self._windows_list[wdw_name]['srs']]['spheroid']]['e']
        a = self._spheroids_dict[self._srs_params_dict[self._windows_list[wdw_name]['srs']]['spheroid']]['a']
        es = 2 * f - pow(f, 2)

        fi0_rad = round(radians(self._srs_params_dict[self._windows_list[wdw_name]['srs']]['fi0']), 9)
        lambda0_rad = round(radians(self._srs_params_dict[self._windows_list[wdw_name]['srs']]['lambda0']), 9)

        qp = (1 - es) * ((1 / (1 - es)) -
                         ((1 / (2 * e)) * log((1 - e) / (1 + e))))
        q0 = (1 - es) * ((sin(fi0_rad) / (1 - (pow(e, 2) * pow(sin(fi0_rad), 2)))) -
                         ((1 / (2 * e)) * log((1 - (e * sin(fi0_rad))) / (1 + (e * sin(fi0_rad))))))
        beta0 = asin(q0 / qp)
        Rq = a * pow((qp / 2), 0.5)
        D = a * (cos(fi0_rad) / (pow((1 - (pow(e, 2) * pow(sin(fi0_rad), 2))), 0.5))) / (
            Rq * cos(beta0))

        rho = pow((pow(((x_coord - self._srs_params_dict[self._windows_list[wdw_name]['srs']]['FE']) / D),
                                 2) + pow(
            ((y_coord - self._srs_params_dict[self._windows_list[wdw_name]['srs']]['FN']) * D), 2)), 0.5)
        if rho == 0.0:
            rho = 0.000000001
        C = 2 * asin(rho / fabs(2 * Rq))

        BetaPrimo = round(asin((cos(C) * sin(beta0)) + ((D * (
            y_coord - self._srs_params_dict[self._windows_list[wdw_name]['srs']]['FN']) * sin(C) * cos(
            beta0)) / rho)), 9)

        lon_rad = lambda0_rad + atan(
            ((x_coord - self._srs_params_dict[self._windows_list[wdw_name]['srs']]['FE']) * sin(C)) / \
            (D * rho * cos(beta0) * cos(C) - (
                pow(D, 2) * (y_coord - self._srs_params_dict[self._windows_list[wdw_name]['srs']]['FN']) * sin(
                    beta0) * sin(C))))

        lat_rad = BetaPrimo + (self._wdw_custom_dist_coefficient[wdw_name] * (
            pow(e, 3) / 3 + (31 * pow(e, 4)) / 180 + (517 * pow(e, 6)) / 5040) * sin(2 * BetaPrimo)) + \
                  (((23 * pow(e, 4)) / 360 + (251 * pow(e, 6)) / 3780) * sin(4 * BetaPrimo)) + \
                  (((761 * pow(e, 6)) / 45360) * sin(6 * BetaPrimo))

        lon = degrees(lon_rad)
        lat = degrees(lat_rad)

        return lon, lat

    ##This method is an utility to convert decimal degrees in degrees, minutes, seconds format
    #@param dd degree expressed in decimal degrees (dd)
    #@return a tuple like degrees, minutes, seconds
    @staticmethod
    def decdeg2dms(dd):

        is_positive = dd >= 0
        dd = abs(dd)
        minutes, seconds = divmod(dd * 3600, 60)
        degrees, minutes = divmod(minutes, 60)
        degrees = degrees if is_positive else -degrees

        return degrees, minutes, seconds

    ##This method is an utility to obtain the custom SRS definition as Proj4 string
    #@param window_name The name of the window whom SRS belongs to
    #@return a string defining the Proj4
    def get_srs_as_proj(self, window_name):
        srs_name = self._windows_list[window_name]['srs']
        srs_ogc_wkt = self._srs_ogcwkt_dict[srs_name]
        srs_wkt = osr.SpatialReference()
        srs_wkt.ImportFromWkt(srs_ogc_wkt)
        srs_proj = srs_wkt.ExportToProj4()
        return srs_proj

    ##This method is an utility to obtain the custom SRS definition as OGC WKT
    #@param window_name The name of the window whom SRS belongs to
    #@return a string defining the OGC WKT
    def get_srs_as_wkt(self, window_name):

        srs_name = self._windows_list[window_name]['srs']
        srs_ogc_wkt = self._srs_ogcwkt_dict[srs_name]

        return srs_ogc_wkt
    ##This method is an utility to obtain the custom SRS definition as OGC WKT
    #@param remote sensing window_name The name of the window whom SRS belongs to
    #@return a string defining the OGC WKT
    def get_rs_srs_as_wkt(self, window_name):

        srs_name = self._rs_windows_list[window_name]['srs']
        srs_ogc_wkt = self._srs_ogcwkt_dict[srs_name]

        return srs_ogc_wkt
    ##This method is an utility to retrieve window boundaries in GCS as defined in the related dictionary
    #@param window_name The name of the window
    #@return a list of tuple representing coordinates of bottom left and top right point of the window
    def get_wdw_bounds(self, window_name):
        bounds = [self._windows_list[window_name]['bl'][0], self._windows_list[window_name]['bl'][1], self._windows_list[window_name]['tr'][0], self._windows_list[window_name]['tr'][1]]

        return bounds

    ##This method is an utility to retrieve remote sensing window boundaries in GCS as defined in the related dictionary
    #@param window_name The name of the window
    #@return a list representing coordinates of bottom left and top right point of the window
    def get_rs_wdw_bounds(self, window_name):
        bounds = [self._rs_windows_list[window_name]['bl'][0], self._rs_windows_list[window_name]['bl'][1], self._rs_windows_list[window_name]['tr'][0], self._rs_windows_list[window_name]['tr'][1]]

        return bounds

    ##This method is an utility to know if the window name is in the list of available abbreviations
    #@param wnd_name The window name to check
    #@return True if the window is a valid abbreviation
    def is_wdw_name(self, wnd_name):
        ret = False
        if wnd_name in self._windows_list:
            ret = True

        return ret

    ##This method is an utility to retrieve a valid spatial reference object by window name
    #@param wnd_name The window name for the srs
    #@return spatial reference object
    #@code
    #Example:
    #
    #from globecast_geodesy import Geodesy
    #gd = Geodesy()
    #srs = gd.get_srs_by_wnd('CHN')
    #@endcode
    def get_srs_by_wnd(self, wnd_name):

        return self._srs_osr_dict[wnd_name]

    ##This function is an utility to projecting or reprojecting rasters. 
    ##If a GLOBECAST window name is passed it will project the input raster in the specific reference system.
    #@n One among optional arguments srs_output, srs_out_wkt or wnd_name has to be passed in order to run the conversion
    #
    #@param in_raster Path to the input raster to project [Mandatory]
    #@param srs_input The source spatial reference as a valid OSR spatial reference object (i.e. returned by get_srs_by_wnd function) [Optional]
    #@param srs_output The output spatial reference as a valid OSR spatial reference object (i.e. returned by get_srs_by_wnd function) [Optional]
    #@param srs_in_wkt The source spatial reference in OGC WKT. If not specified, the function get the raster one. [Optional]
    #@param srs_out_wkt The destination spatial reference in OGC WKT if a window name is passed it is not evaluated [Optional]
    #@param out_cell_size The output raster pixel size in projection unit [Mandatory]
    #@param wnd_name The project window name as defined in windows dictionary [Optional]
    #@return A new raster dataset projected (geotiff format)
    #@code
    #Example:
    #from globecast_geodesy import Geodesy
    #gd = Geodesy()
    #gd.project_raster(in_raster='<Path_to_Source_Raster>', wnd_name='SAM', out_cell_size=1000)
    #@endcode
    def project_raster(self, in_raster='', out_raster='', srs_input=None, srs_output=None, srs_in_wkt='', srs_out_wkt='', wnd_name='', out_cell_size=''):

        ds_rst_in = gdal.Open(in_raster)
        # cell_size = float(out_cell_size)
        cell_size = int(out_cell_size)
        if out_raster == '':
            out_raster = in_raster[:-4] + '_projected.tif'
        if os.path.exists(out_raster):
            os.unlink(out_raster)
        srs_in = osr.SpatialReference()
        if srs_input and srs_in_wkt == '':
            srs_in = srs_input
        elif not srs_input and srs_in_wkt == '':
            srs_in = osr.SpatialReference()
            srs_in.ImportFromWkt(ds_rst_in.GetProjection())
        else:
            srs_in.ImportFromWkt(srs_in_wkt)

        srs_in_proj = srs_in.ExportToProj4()

        srs_out = osr.SpatialReference()
        if srs_output and srs_out_wkt == '':
            srs_out = srs_output
        elif not srs_output and srs_out_wkt != '':
            srs_out.ImportFromWkt(srs_out_wkt)

        if wnd_name == '' and srs_out_wkt != '' and not srs_output:
            srs_out.ImportFromWkt(srs_out_wkt)
        elif wnd_name != '':
            srs_out = self.get_srs_by_wnd(wnd_name)
            # srs_out_wkt = self.get_srs_as_wkt(wnd_name)
            # srs_out.ImportFromWkt(srs_out_wkt)

        srs_out_proj = srs_out.ExportToProj4()

        subprocess.call(['gdalwarp', '-s_srs', srs_in_proj, '-t_srs', srs_out_proj, '-tr', str(cell_size), str(cell_size), in_raster, out_raster])

        return 0

    ##This function projects a given shapefile into a reference system belonging to GLOBECAST projections domain
    #@param shp The shapefile to be projected
    #@param out_srs The output Spatial Reference System
    #@param shp_out The name of output shapefile
    #@return 0 in case of success, 1 otherwise
    def project_layer(self, shp, out_srs, shp_out):

        driver = ogr.GetDriverByName('ESRI Shapefile')
        # get the input layer
        inDataSet = driver.Open(shp)
        inLayer = inDataSet.GetLayer()
        inLayerDefn = inLayer.GetLayerDefn()
        geom_type = inLayerDefn.GetGeomType()

        # input SpatialReference
        inSpatialRef = inLayer.GetSpatialRef()

        # output SpatialReference
        outSpatialRef = osr.SpatialReference()
        if self._srs_ogcwkt_dict.has_key(out_srs):
            outSpatialRef.ImportFromWkt(self._srs_ogcwkt_dict[out_srs])
        else:
            print ('Spatial Reference System not in list for GLOBECAST Geodesy library: ' +
                   str([sr for sr in self._srs_ogcwkt_dict.keys()]))
            return 0
        # create the CoordinateTransformation
        coordTrans = osr.CoordinateTransformation(inSpatialRef, outSpatialRef)

        # create the output layer
        if shp_out == None:
            outputShapefile = shp[:-4] + '_reprojected.shp'
        else:
            outputShapefile = shp_out
        if os.path.exists(outputShapefile):
            driver.DeleteDataSource(outputShapefile)
        outDataSet = driver.CreateDataSource(outputShapefile)
        outLayer = outDataSet.CreateLayer(name="base", srs=outSpatialRef, geom_type=geom_type)

        # add fields
        for i in range(0, inLayerDefn.GetFieldCount()):
            fieldDefn = inLayerDefn.GetFieldDefn(i)
            outLayer.CreateField(fieldDefn)

        # get the output layer's feature definition
        outLayerDefn = outLayer.GetLayerDefn()

        # loop through the input features
        inFeature = inLayer.GetNextFeature()
        while inFeature:
            # get the input geometry
            geom = inFeature.GetGeometryRef()
            # reproject the geometry
            geom.Transform(coordTrans)
            # create a new feature
            outFeature = ogr.Feature(outLayerDefn)
            # set the geometry and attribute
            outFeature.SetGeometry(geom)
            for i in range(0, outLayerDefn.GetFieldCount()):
                outFeature.SetField(outLayerDefn.GetFieldDefn(i).GetNameRef(), inFeature.GetField(i))
            # add the feature to the shapefile
            outLayer.CreateFeature(outFeature)
            # destroy the features and get the next input feature
            outFeature.Destroy()
            inFeature.Destroy()
            inFeature = inLayer.GetNextFeature()

        # close the shapefiles
        inDataSet.Destroy()
        outDataSet.Destroy()
        return 0

    @staticmethod
    def cordex2wgs(lon_rp, lat_rp, lon_r, lat_r):
        lon_r = radians(float(lon_r))
        lat_r = radians(float(lat_r))

        theta = radians((90 - lat_rp))
        phi = radians(-lon_rp)

        x_r = cos(lon_r) * cos(lat_r)
        y_r = sin(lon_r) * cos(lat_r)
        z_r = sin(lat_r)

        x = cos(theta) * cos(phi) * x_r + sin(phi) * y_r + sin(theta) * cos(phi) * z_r
        y = -cos(theta) * sin(phi) * x_r + cos(phi) * y_r - sin(theta) * sin(phi) * z_r
        z = -sin(theta) * x_r + cos(theta) * z_r

        lat = degrees(asin(z))
        lon = degrees(atan2(y, x))
        return lon, lat








