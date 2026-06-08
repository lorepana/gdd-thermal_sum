# -*- coding: utf-8 -*-
##@package rum_utility This module collects some methods useful for building RUM files ancillary datasets.
#Required modules:
#
# -> GDAL 1.11.0 or above
#@n
# -> osgeo 1.11.0 or above
#@n
# -> globecast_geodesy v 0.1
#@n
# -> rtree 0.8.2
#@n
# -> numpy
#@author Lorenzo Panarello
#@version 0.1
from __future__ import division
import os
import sys
import subprocess
import math
import csv
import cx_Oracle
import xml.etree.ElementTree as et
from osgeo import ogr
from osgeo import osr
from osgeo import gdal
from osgeo import gdalconst
import numpy as np
from rtree import index
from globecast_geodesy import Geodesy

__author__ = 'Lorenzo Panarello'
__version__ = '0.1'


class RumObject():
    ##The object constructor: here are initialized object's variables and structures.
    #Object needs an Image to use as a template to initialize all spatial informations.
    #A valid GLOBECAST window code (see globecast_geodesy documentation) is mandatory.
    #
    #@param img_template The path to the indicator image used as template to build AFIs [Mandatory]
    #@param glo_wnd A valid GLOBECAST3 ROI code [Mandatory]
    #@param log_file_path The location for log file [Optional]
    #
    #@code
    #Example:
    #from rum_utility import RumObject
    #myRum = RumObject(img_template='<path_to_img>', glo_wnd='CHN', log_file_path='path_to_log_dir')
    #@endcode
    def __init__(self, img_template='', glo_wnd='', log_file_path=''):
        self.gd = Geodesy()
        self.app_dir = os.path.dirname(os.path.realpath(__file__))
        self.app_dir = self.app_dir.replace('\\', '/')
        self._img_dir = os.path.dirname(img_template)
        self._img_template = img_template
        self._glo_wnd = glo_wnd
        self._afi_zonal_raster = self._img_dir + '/zonal_index.tif'
        self._geomatrix = self.get_raster_info(self._img_template)[0]
        self._width_px = self.get_raster_info(self._img_template)[1]
        self._height_px = self.get_raster_info(self._img_template)[2]
        self._img_srs_orig = self.get_raster_info(self._img_template)[3]
        self._wnd_srs_wkt = self.gd.get_srs_as_wkt(self._glo_wnd)
        self._idx_feat_class = index.Index(interleaved=False)
        self._indexed_feat_class = ''
        self.__program_name__ = 'agri4cast_automated_image_processing_chain'
        self._arr_hdr_template = ['description','samples','lines','bands','data type','interleave','file type',
                                  'values','flags','sensor type','days','date','spatial_reference_system','program','comment']
        if log_file_path == '':
            self._log_file = self._img_dir + '/log_rum.txt'
        else:
            self._log_file = log_file_path + '/log_rum.txt'
        if os.path.exists(self._log_file):
            os.unlink(self._log_file)
        if os.path.exists(self.app_dir + '/' + 'conn.xml'):
            self._connection_file = self.app_dir + '/' + 'conn.xml'
            conn_xml_tree = et.parse(self._connection_file)
            conn_xml_root = conn_xml_tree.getroot()
            if conn_xml_root.get('name') == 'RUM':
                for conn in conn_xml_root.iter('CONNECTION'):

                    self._user = conn.find('USER').text
                    self._pwd = conn.find('PASSWORD').text
                    self._host = conn.find('HOST').text
                    self._service_name = conn.find('SERVICE_NAME').text
                    self._region_table = conn.find('TABLE_RUM_REGION').text
                    self._tresholds_table = conn.find('TABLE_TRESHOLDS').text
                    for roi in conn.find('SCHEMA'):
                        if roi.get('name') == self._glo_wnd:
                            self._schema = roi.text
        self.sensors_dict = {"IDSENSOR":['2','5','8','10','11','1001'],
                             "SENSOR":['v','m','g','o','p','GIO'],
                             "DESCRIPTOR":['VGT','MOH','MSG','AVM','PV1','GIO']}
        self.variables_dict = {"IDVARIABLE":['1','4','5','7','21','22','51','57','71','72','101','102','103','104','105','106','110'],
                               "VARIABLE":['i','t','p','a','ip','ap','k','bp','r','t','n','x','q','o','e'],
                               "DESCRIPTOR":["NDVI","LST","DMP","fAPAR","NDVI_ip","fAPAR_ap","NDVIs","fAPARs","NDVI_kp","fAPAR_bp",
                                             "DSSF","LSTavg","LSTavg","LSTmin","LSTmax","Snow","Albedo","ET"]}

    def _log_messages(self, msg):
        # logging function
        file_log = open(self._log_file, 'a')
        file_log.write(str(msg) + "\n")
        file_log.close()
        return 0

    ## Get the main geo infos from input raster
    #
    # Geomatrix elements:
    #
    # [0] = top left x (x Origin)
    #
    # [1] = w-e pixel resolution (pixel Width)
    #
    # [2] = rotation, 0 if image is "north up"
    #
    # [3] = top left y (y Origin)
    #
    # [4] = rotation, 0 if image is "north up"
    #
    # [5] = n-s pixel resolution (pixel Height)
    #
    #@param in_raster The input raster
    #@return A Tuple like this: GeoMatrix, Cols, Rows, Projection
    @staticmethod
    def get_raster_info(in_raster):
        data_types_desc_list = ['Unknown', 'Byte', 'UInt16', 'Int16', 'UInt32', 'Int32', 'Float32', 'Float64', 'CInt16' ,'CInt32', 'CFloat32', 'CFloat64']
        data_types_code_list = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11]
        ds_rst_in = gdal.Open(in_raster)
        gt = ds_rst_in.GetGeoTransform()
        width = ds_rst_in.RasterXSize
        height = ds_rst_in.RasterYSize
        raster_proj = ds_rst_in.GetProjection()
        band = ds_rst_in.GetRasterBand(1)
        raster_data_type = 'Unknown'
        for cd, ds in zip(data_types_code_list, data_types_desc_list):
            if band.DataType == cd:
                raster_data_type = ds

        return gt, width, height, raster_proj, raster_data_type

    def _create_spatial_indexes(self, fc):

        self._log_messages('Index creation on ' + str(fc))

        try:
            self._indexed_feat_class = fc
            idx = index.Index(interleaved=False)
            driver = ogr.GetDriverByName('ESRI Shapefile')
            ds_fc_in = driver.Open(self._indexed_feat_class)
            layer_fc_in = ds_fc_in.GetLayer()

            self._log_messages('Features count: ' + str(layer_fc_in.GetFeatureCount()))

            for fid in range(0, layer_fc_in.GetFeatureCount()):
                feat = layer_fc_in.GetFeature(fid)
                feat_geom = feat.GetGeometryRef()
                xmin, xmax, ymin, ymax = feat_geom.GetEnvelope()
                idx.insert(fid, (xmin, xmax, ymin, ymax))

            ds_fc_in.Release()

            self._log_messages('Index successfully generated.')
            return idx

        except Exception as ErrorDesc:
            self._log_messages("_create_spatial_indexes...Error: " + str(ErrorDesc))

    ##This function performs a spatial join between two vector layers as Shapefiles and perform a statistical computation on a numeric field of joined feature class.
    #Returns an output shapefile named join_output.shp and placed in the same directory of target feature class.
    #
    #@param fc_target The source feature class [Mandatory]
    #@param join_fc The feature class to join spatially [Mandatory]
    #@param stat Statistic to compute (it could be one among ['mean' (Default), 'sum', 'count'] [Optional]
    #@param stat_field The numeric field of on which to perform the statistic calculation [Optional]
    #@param output_join_file The path to output join file [Optional]
    #
    #@return Shapefile feature class
    #
    #@code
    #Example:
    #from rum_utility import RumObject
    #myRum = RumObject(img_template='<path_to_img>',  glo_wnd='CHN', log_file_path='path_to_log_dir')
    #myRum.spatial_join(fc_target='<path_to_source_shapefile>', join_fc='<path_to_join_shapefile>', stat='mean', stat_field='AREA')
    #@endcode
    def spatial_join(self, fc_target='', join_fc='', stat='', stat_field='', output_join_file=''):

        self._log_messages('Spatial joining ' + str(fc_target) + ' with ' + str(join_fc))
        self._log_messages('Statistic ' + str(stat) + ' on ' + str(stat_field))
        try:
            if stat == '':
                stat = 'mean'

            idx = self._create_spatial_indexes(join_fc)
            driver = ogr.GetDriverByName('ESRI Shapefile')
            ds_fc_target = driver.Open(fc_target)
            layer_fc_target = ds_fc_target.GetLayer()
            ds_fc_join = driver.Open(join_fc)
            layer_fc_join = ds_fc_join.GetLayer()
            if output_join_file == '':
                fc_output = os.path.dirname(fc_target) + '/join_output.shp'
            else:
                fc_output = output_join_file

            if os.path.isfile(fc_output):
                driver.DeleteDataSource(fc_output)
            ds_fc_output = driver.CreateDataSource(fc_output)
            spatial_ref = layer_fc_target.GetSpatialRef()
            lay_out = ds_fc_output.CreateLayer('join_output', spatial_ref, geom_type=ogr.wkbPolygon)

            feat_in_dfn = layer_fc_target.GetLayerDefn()
            for i in range(feat_in_dfn.GetFieldCount()):
                field_defn = feat_in_dfn.GetFieldDefn(i)
                lay_out.CreateField(field_defn)

            self._log_messages('Adding stat_field for the join.')
            #adding stat_field for the join

            if stat == 'sum':
                field_defn = ogr.FieldDefn('SUM', ogr.OFTReal)
            elif stat == 'count':
                field_defn = ogr.FieldDefn('COUNT', ogr.OFTInteger)
            elif stat == 'mean':
                field_defn = ogr.FieldDefn('MEAN', ogr.OFTReal)

            feat_out_dfn = feat_in_dfn
            lay_out.CreateField(field_defn)
            feat_out_dfn.AddFieldDefn(field_defn)

            out_feature = ogr.Feature(feat_out_dfn)
            for feat_pixel in layer_fc_target:
                feat_geom_pixel = feat_pixel.GetGeometryRef()

                out_feature.SetGeometry(feat_geom_pixel)
                for z in range(feat_in_dfn.GetFieldCount()):
                    #self._log_messages('Setto il campo '  + str(z) + ' con il valore ' + str(feat_in.GetField(z)))
                    out_feature.SetField(z, feat_pixel.GetField(z))

                envelope = feat_geom_pixel.GetEnvelope()
                query_bound = (envelope[0], envelope[1], envelope[2], envelope[3])
                #self._log_messages('Query bound: ' + str(query_bound))
                list_ids = list(idx.intersection(query_bound))
                statistic_array = []

                if len(list_ids) > 0:
                    statistic_array = []
                    for fid in list_ids:
                        if stat == 'mean' or stat == 'sum':
                            feat = layer_fc_join.GetFeature(fid)
                            statistic_array.append(feat.GetField(feat.GetFieldIndex(stat_field)))
                        elif stat == 'count':
                            statistic_array.append(1)

                #self._log_messages('Calculating stats..')
                if stat == 'sum':
                    #self._log_messages('Calculating sum..')
                    stat_value = sum(statistic_array)
                    #self._log_messages('SUM = ' + str(stat_value))
                    out_feature.SetField('SUM', stat_value)
                elif stat == 'count':
                    stat_value = len(statistic_array)
                    out_feature.SetField('COUNT', stat_value)
                elif stat == 'mean':
                    stat_value = float(sum(statistic_array)) / len(statistic_array) if len(
                        statistic_array) > 0 else float('nan')
                    out_feature.SetField('MEAN', stat_value)

                lay_out.CreateFeature(out_feature)

            self._log_messages('Finish..')
            ds_fc_target.Release()
            ds_fc_join.Release()
            ds_fc_output.Release()
            idx.close()

        except Exception as ErrorDesc:
            self._log_messages("spatial_join...Error: " + str(ErrorDesc))

    ##This function vectorizes a raster dataset (.tif) returning a polygon shapefile.
    #
    #@param input_raster The raster dataset to vectorize [Mandatory]
    #@param masking_raster The raster dataset to mask output, (validity > 0) [Optional]
    #@param output_shp The output shapefile [Optional]
    #@param field_name Specify a field name for the attribute table (default is 'GRIDCODE') [Optional]
    #
    #@return Shapefile feature class
    #
    #@code
    #Example:
    #from rum_utility import RumObject
    #myRum = RumObject(img_template='<path_to_img>',  glo_wnd='CHN', log_file_path='path_to_log_dir')
    #myRum.polygonize_raster(input_raster='<path_to_input_raster>', masking_raster='<path_to_mask>', field_name='VALUE')
    #@endcode
    @staticmethod
    def polygonize_raster(input_raster='', masking_raster='', output_shp='', field_name=''):

        if field_name == '':
            field_name = 'GRIDCODE'

        if output_shp == '':
            dst_layername = os.path.basename(input_raster[:-4] + '_polygonized')
        else:
            dst_layername = os.path.basename(output_shp)

        drv = ogr.GetDriverByName("ESRI Shapefile")

        if os.path.isfile(os.path.dirname(input_raster) + "/" + dst_layername + ".shp"):
            drv.DeleteDataSource(os.path.dirname(input_raster) + "/" + dst_layername + ".shp")

        if masking_raster != '':
            arg_list = ['-mask', masking_raster, input_raster, '-f', 'ESRI Shapefile',
                        os.path.dirname(input_raster) + "/" + dst_layername + ".shp", dst_layername + ".shp",
                        field_name]
        else:
            arg_list = [input_raster, '-f', 'ESRI Shapefile',
                        os.path.dirname(input_raster) + "/" + dst_layername + ".shp", dst_layername + ".shp",
                        field_name]

        theproc = subprocess.Popen([sys.executable, "C:/Program Files/GDAL/gdal_polygonize.py"] + arg_list)
        theproc.communicate()

        ds_rst_in = None

    @staticmethod
    def _read_grid(fname):
        g = gdal.Open(fname)
        grid = g.ReadAsArray()
        return grid

    @staticmethod
    def _read_grid_no_data(fname):
        g = gdal.Open(fname)
        data = g.ReadAsArray()
        no_data = g.GetRasterBand(1).GetNoDataValue()
        mask = np.where(data == no_data, 0, 1)
        return mask, data

    ##This function creates a zonal index raster based on an input geomatrix.
    #
    #This is useful to create a zonal statistic or to polygonize for a spatial joining
    #
    #@param gt A valid geomatrix object obtained from get_geomatrix function or get_raster_info function [Mandatory]
    #@param cols Number of cols for the raster obtained from get_raster_info function [Mandatory]
    #@param rows Number of rows for the raster obtained from get_raster_info function [Mandatory]
    #@param srs_in A valid OSR spatial reference (use get_raster_info function to get it from input image) [Optional]
    #@param output_raster Path to output raster name [Optional]
    #@output_raster A valid full path to a new output raster dataset (.tif), if not specified the default <img_path>/zonal_index.tif [Optional]
    #
    #@return Shapefile feature class named zonal_index.tif and placed in the same directory of input raster dataset
    #
    #@code
    #Example:
    #from rum_utility import RumObject
    #myRum = RumObject(img_template='<path_to_img>',  glo_wnd='CHN', log_file_path='path_to_log_dir')
    #geo_matrix_infos = myRum.get_raster_info(myRum._img_template)
    #myRum.create_zonal_raster(geo_matrix_infos[0], geo_matrix_infos[1], geo_matrix_infos[2], geo_matrix_infos[3], geo_matrix_infos[4])
    #@endcode
    def create_zonal_raster(self, gt, cols, rows, srs_in, output_raster=''):
        pixel_size = gt[5]
        ids_matrix = np.arange(rows * cols).reshape(rows, cols)
        driver = gdal.GetDriverByName('GTiff')
        if output_raster == '':
            dst_ds = driver.Create(self._afi_zonal_raster, cols, rows, 1, gdal.GDT_Int32)
        else:
            dst_ds = driver.Create(output_raster, cols, rows, 1, gdal.GDT_Int32)
        if gt[0] < 0 and gt[3] > 0:
            dst_ds.SetGeoTransform((gt[0], -pixel_size, 0, gt[3], 0, pixel_size))
        elif gt[0] > 0 and gt[3] < 0:
            dst_ds.SetGeoTransform((gt[0], pixel_size, 0, gt[3], 0, -pixel_size))
        else:
            dst_ds.SetGeoTransform((gt[0], gt[1], 0, gt[3], 0, gt[5]))

        dst_ds.SetProjection(srs_in)
        band = dst_ds.GetRasterBand(1)
        band.WriteArray(ids_matrix)

        dst_ds = None

    ##This function performs a raster resampling using average statistical method.
    #
    #@param in_raster Input raster dataset [Mandatory]
    #@param out_raster Output raster dataset [Mandatory]
    #@param template_raster A raster dataset to use as a template for new pixel size and extent [Optional]
    #@param pixel_size Specify manually a new pixel size [Optional]
    #@param px_coeff Specify a multiplier for new rows and columns - default is 1 (eg. to obtain one fourth of original dimension fraction must be 0.25) [Optional]
    #
    #@return Raster dataset
    #
    #@code
    #Example:
    #from rum_utility import RumObject
    #myRum = RumObject(img_template='<path_to_img>',  glo_wnd='CHN', log_file_path='path_to_log_dir')
    #myRum.raster_resample('<path_to_input_raster>', '<path_to_output_raster>', template_raster='<path_to_zonal_index_for_example>', pixel_size==0.0089285714)
    #@endcode
    @staticmethod
    def raster_resample(in_raster, out_raster, template_raster='', pixel_size=0.0, px_coeff=1.):

        if template_raster == '':
            ds_rst_in = gdal.Open(in_raster)
            geomatrix = ds_rst_in.GetGeoTransform()
            cols = ds_rst_in.RasterXSize
            rows = ds_rst_in.RasterYSize
            ext = RumObject._get_extent(geomatrix, cols, rows)
        else:
            ds_rst_in = gdal.Open(template_raster)
            geomatrix = ds_rst_in.GetGeoTransform()
            cols = ds_rst_in.RasterXSize
            rows = ds_rst_in.RasterYSize
            ext = RumObject._get_extent(geomatrix, cols, rows)

        if os.path.exists(out_raster):
            os.unlink(out_raster)

        if px_coeff != 1.:
            #to_cols = cols * fraction
            #to_rows = rows * fraction
            #subprocess.call(['gdalwarp', in_raster, out_raster, '-te', str(ext[0][0]), str(ext[1][1]), str(ext[2][0]), str(ext[0][1]), '-ts', str(to_cols), str(to_rows), '-r', 'average'])
            pixel_size = geomatrix[1] * px_coeff
            print('pixel size = ' + str(pixel_size))
            subprocess.call(['gdalwarp', in_raster, out_raster, '-te', str(ext[0][0]), str(ext[1][1]), str(ext[2][0]),
                             str(ext[0][1]), '-tr', str(pixel_size), str(pixel_size), '-ot', 'Byte', '-r', 'near'])
        # elif pixel_size != 0.0:
        #     subprocess.call(['gdalwarp', in_raster, out_raster, '-te', str(ext[0][0]), str(ext[1][1]), str(ext[2][0]),
        #                      str(ext[0][1]), '-tr', str(pixel_size), str(pixel_size), '-r', 'average'])
        else:
            pixel_size = geomatrix[1]
            print('pixel size = ' + str(pixel_size))
            subprocess.call(['gdalwarp', in_raster, out_raster, '-te', str(ext[0][0]), str(ext[1][1]), str(ext[2][0]),
                             str(ext[0][1]), '-tr', str(pixel_size), str(pixel_size), '-ot', 'Byte', '-r', 'near'])

        ds_rst_in = None

    ##This function performs a conversion from vector to raster (limited to a polygon vector dataset).
    #
    #@param shp_in Input vector dataset (.shp) [Mandatory]
    #@param pixel_size Output raster pixel size. If a raster is passed as a template [Optional]
    #@param value_field A raster dataset to use as a template for new pixel size and extent [Optional]
    #@param burn_val Specify manually a new pixel value [Optional]
    #@param raster_out Specify a raster name for the output [Optional]
    #@param raster_template
    #@param srs_out Specify a valid spatial reference as OGC WKT. If not passed the shp_in sr will be used. [Optional]
    #
    #@return Raster dataset
    #
    #@code
    #Example:
    #from rum_utility import RumObject
    #myRum = RumObject(img_template='<path_to_img>',  glo_wnd='CHN', log_file_path='path_to_log_dir')
    #myRum.raster_resample('<path_to_input_raster>', '<path_to_output_raster>', template_raster='<path_to_zonal_index_for_example>', pixel_size==0.0089285714)
    #@endcode
    @staticmethod
    def rasterize_vectors(shp_in='', pixel_size=0.0, value_field='', burn_val='', raster_template='', raster_out='',
                          srs_out=''):
        vect_fld_type_vs_rst_data_type_dict = {'Integer': gdal.GDT_UInt32, 'Real': gdal.GDT_Float64,
                                               'Integer64': gdal.GDT_UInt32, 'String': gdal.GDT_Unknown}
        NoData_value = 0
        if raster_out == '':
            raster_fn = shp_in[:-4] + '_rasterized.tif'
        else:
            raster_fn = raster_out
        # Open the data source and read in the extent
        source_ds = ogr.Open(shp_in)
        source_layer = source_ds.GetLayer()
        layerDefinition = source_layer.GetLayerDefn()
        data_type = gdal.GDT_Float64
        fld_type = ''
        for i in range(layerDefinition.GetFieldCount()):
            fieldName = layerDefinition.GetFieldDefn(i).GetName()
            if fieldName == value_field:
                fld_type = layerDefinition.GetFieldDefn(i).GetType()
                break

        if fld_type in vect_fld_type_vs_rst_data_type_dict.iterkeys():
            data_type = vect_fld_type_vs_rst_data_type_dict[fld_type]

        if fld_type == '':
            data_type = gdal.GDT_UInt32

        srs = osr.SpatialReference()
        if srs_out == '':
            srs = source_layer.GetSpatialRef()
        else:
            srs.ImportFromWkt(srs_out)
        if raster_template == '' and pixel_size != 0.0:
            x_min, x_max, y_min, y_max = source_layer._get_extent()
            # Create the destination data source
            x_res = int((x_max - x_min) / pixel_size)
            y_res = int((y_max - y_min) / pixel_size)
        else:
            template_rst = gdal.Open(raster_template)
            gt = template_rst.GetGeoTransform()
            pixel_size = gt[1]
            x_min = gt[0]
            y_max = gt[3]
            x_res = template_rst.RasterXSize
            y_res = template_rst.RasterYSize
        if os.path.isfile(raster_fn):
            os.unlink(raster_fn)

        target_ds = gdal.GetDriverByName('GTiff').Create(raster_fn, x_res, y_res, 1, data_type)
        target_ds.SetGeoTransform((x_min, pixel_size, 0, y_max, 0, -pixel_size))
        target_ds.SetProjection(srs.ExportToWkt())
        band = target_ds.GetRasterBand(1)
        band.SetNoDataValue(NoData_value)

        # Rasterize
        if value_field != '' and burn_val == '':
            gdal.RasterizeLayer(target_ds, [1], source_layer, None, None, [1],
                                ['ALL_TOUCHED=FALSE', 'ATTRIBUTE=' + str(value_field)])
        elif burn_val != '':
            gdal.RasterizeLayer(target_ds, [1], source_layer, None, None, [int(burn_val)],
                                ['ALL_TOUCHED=FALSE', ])
        else:
            gdal.RasterizeLayer(target_ds, [1], source_layer, None, None, [1], ['ALL_TOUCHED=FALSE', ])

        target_ds = None

    ##This function creates a point shapefile starting from a raster dataset
    #
    #@param in_raster The input raster dataset [Mandatory]
    #@param out_point_shape The output point shapefile [Mandatory]
    #
    #@return A point shapefile
    @staticmethod
    def raster_to_point(in_raster, out_point_shape):

        ds_rst_in = gdal.Open(in_raster)
        geomatrix = ds_rst_in.GetGeoTransform()
        srs_in = osr.SpatialReference()
        srs_in.ImportFromWkt(ds_rst_in.GetProjection())
        pixel_size = geomatrix[1]
        ul = (geomatrix[0], geomatrix[3])
        origin_x = ul[0] + (pixel_size / 2)
        origin_y = ul[1] - (pixel_size / 2)

        drv = ogr.GetDriverByName('ESRI Shapefile')
        if os.path.exists(out_point_shape):
            drv.DeleteDataSource(out_point_shape)
        ds_point_out = drv.CreateDataSource(out_point_shape)
        point_layer = ds_point_out.CreateLayer('point', srs_in, geom_type=ogr.wkbPoint)
        fieldDefn = ogr.FieldDefn('GRIDCODE', ogr.OFTInteger)
        point_layer.CreateField(fieldDefn)
        featDfn = point_layer.GetLayerDefn()
        pnt_feature = ogr.Feature(featDfn)

        grid_matrix = ds_rst_in.ReadAsArray()
        value_matrix = np.where(grid_matrix > 0, grid_matrix, 0)
        ele = np.nditer(value_matrix, flags=['multi_index', 'external_loop'])
        tot_nozeros = np.count_nonzero(value_matrix)

        i = 0
        j = float((tot_nozeros / 100))

        while not ele.finished:

            if ele[0] > 0:
                i += 1
                p = int(i / j)
                #progress bar
                if p in range(100):
                    sys.stdout.write("\r%d%%" % p)
                    sys.stdout.flush()
                #print 'value %d <%s> ' %(ele[0], ele.multi_index)

                offset_x = ele.multi_index[1] * pixel_size
                offset_y = ele.multi_index[0] * pixel_size

                x_coord = origin_x + offset_x
                y_coord = origin_y - offset_y

                pnt = ogr.Geometry(ogr.wkbPoint)
                pnt.AddPoint_2D(x_coord, y_coord)
                pnt_feature.SetGeometry(pnt)

                pnt_feature.SetField('GRIDCODE', int(ele[0]))

                point_layer.CreateFeature(pnt_feature)

            ele.iternext()

        ogr.DataSource.Release(ds_point_out)
        ds_rst_in = None

    def raster_extract_by_values(self, rst_in='', values_list_to_extract=[], output_dir='', prefix=''):
        source = gdal.Open(rst_in)

        b = source.GetRasterBand(1)
        no_data = b.GetNoDataValue()
        source_arr = b.ReadAsArray()

        geomatrix = self.get_geomatrix(rst_in)
        driver = gdal.GetDriverByName('GTiff')
        if len(values_list_to_extract) > 0:

            for val in values_list_to_extract:
                mask_arr = np.zeros_like(source_arr, np.int8)
                mask_arr[source_arr == val] = 1
                rst_out = driver.Create(output_dir + '/' + str(prefix) + str(val) + '.tif', source_arr.shape[1], source_arr.shape[0], 1, gdalconst.GDT_Byte)
                rst_out.SetGeoTransform(geomatrix)
                rst_out.SetProjection(self.get_raster_info(rst_in)[3])
                band = rst_out.GetRasterBand(1)
                band.WriteArray(mask_arr)
                rst_out = None
        else:
            values_arr = np.unique(source_arr)

            for i in np.nditer(values_arr):
                if i != no_data:
                    mask_arr = np.zeros_like(source_arr, np.int8)
                    mask_arr[source_arr == i] = 1
                    rst_out = driver.Create(output_dir + '/' + str(i) + '.tif', source_arr.shape[1], source_arr.shape[0], 1, gdalconst.GDT_Byte)
                    rst_out.SetGeoTransform(geomatrix)
                    rst_out.SetProjection(self.get_raster_info(rst_in)[3])
                    band = rst_out.GetRasterBand(1)
                    band.WriteArray(mask_arr)
                    rst_out = None
        return 0

    ##This function extracts a raster using a polygon mask. It is possible to specify a condition to be satisfied as a filter.
    #
    #@param inraster The input raster [Mandatory]
    #@param inshape The output shape [Mandatory]
    #@param where_clause The condition filter as a string [Optional / Testing]
    #
    #@return A polygon shapefile
    @staticmethod
    def clip_by_polygon(inraster='', inshape='', where_clause=''):

        ds = ogr.Open(inshape)
        lyr = ds.GetLayer(0)
        lyr.ResetReading()
        ft = lyr.GetNextFeature()
        outraster = inraster.replace('.tif', '_clipped.tif')

        if where_clause != '':
            while ft:
                subprocess.call(
                    ['gdalwarp', inraster, outraster, '-cutline', inshape, '-crop_to_cutline', '-cwhere', where_clause])
                ft = lyr.GetNextFeature()
        else:
            subprocess.call(['gdalwarp', inraster, outraster, '-cutline', inshape, '-crop_to_cutline'])

        ds = None

    ##This function extracts a raster using a rectangle extent passed in as a list
    #
    #@param inraster The input raster [Mandatory]
    #@param outraster The output raster [Mandatory]
    #@param bounds The list representing the extent to clip composed in the order by min_x, min_y, max_x, max_y
    #
    #@return A raster (geotiff file)
    @staticmethod
    def clip_by_bounds(inraster='', outraster='', bounds=[]):
        ds_rst_in = gdal.Open(inraster)
        band_in = ds_rst_in.GetRasterBand(1)
        data_type = band_in.DataType
        gm = RumObject.get_geomatrix(inraster)
        pixel_size = gm[1]
        ul_x, ul_y = RumObject._world2pixel(gm, bounds[0], bounds[3])
        lr_x, lr_y = RumObject._world2pixel(gm, bounds[2], bounds[1])
        ul_x, ul_y = ul_x +1, ul_y
        lr_x, lr_y = lr_x +1, lr_y
        inraster_matrix = ds_rst_in.ReadAsArray()
        out_raster_matrix = inraster_matrix[ul_y:lr_y, ul_x:lr_x]
        driver = gdal.GetDriverByName('GTiff')
        dst_out = driver.Create(outraster, out_raster_matrix.shape[1], out_raster_matrix.shape[0], 1, data_type)
        dst_out.SetGeoTransform([bounds[0], pixel_size, 0, bounds[3], 0, -pixel_size])
        dst_out.SetProjection(ds_rst_in.GetProjection())
        band = dst_out.GetRasterBand(1)
        band.WriteArray(out_raster_matrix)

    ##Get the GeoMatrix of an input raster dataset
    #
    #@param inraster The input raster
    #@return A Geomatrix list object
    @staticmethod
    def get_geomatrix(inraster=''):
        ds = gdal.Open(inraster)
        gt = ds.GetGeoTransform()

        return gt

    ##This function performs a spatial join between two raster dataset and perform a statistical computation using as areas the zonal raster pixel.
    #The method requires target pixel size to be a submultiple of area pixel.
    #
    #@param target_raster The target raster to use for computation (ex. arable land) [Mandatory]
    #@param zonal_raster The raster containing zonal areas [Mandatory]
    #@param out_raster The output raster equal to zonal raster but with computed vals
    #@param stat Statistic to compute (it could be one among ['mean' (Default), 'sum', 'count'] [Optional]
    #@param as_perc Could be True or False and specify if coumputed values are expressed as percentage
    #
    #@return Raster dataset
    @staticmethod
    def raster_spatial_join(target_raster='', zonal_raster='', out_raster='', stat='count', as_perc=False):

        dst_target = gdal.Open(target_raster)
        dst_target_band = dst_target.GetRasterBand(1)
        dst_target_data_type = dst_target_band.DataType
        cols_target = dst_target.RasterXSize
        rows_target = dst_target.RasterYSize
        dst_area = gdal.Open(zonal_raster)
        geomatrix = dst_area.GetGeoTransform()

        cols_area = dst_area.RasterXSize
        rows_area = dst_area.RasterYSize

        window_size = int(rows_target / rows_area)
        print ('rows target:' + str(rows_target))
        print ('rows area:' + str(rows_area))
        print ('window size:' + str(window_size))


        driver = gdal.GetDriverByName('GTiff')
        target_matrix = dst_target.ReadAsArray()
        area_matrix = dst_area.ReadAsArray()
        join_matrix = np.copy(area_matrix)
        if out_raster == '':
            out_raster = os.path.dirname(target_raster) + '/join_output.tif'
        dst_out = driver.Create(out_raster, cols_area, rows_area, 1, dst_target_data_type)
        dst_out.SetGeoTransform(geomatrix)
        dst_out.SetProjection(dst_area.GetProjection())

        ele = np.nditer(area_matrix, flags=['multi_index'])

        tot_nozeros = np.count_nonzero(area_matrix)
        i = 0
        j = float((tot_nozeros / 100))

        while not ele.finished:
            if ele[0] > 0:
                # i += 1
                # p = int(i / j)
                # #progress bar
                # if p in range(100):
                #     sys.stdout.write("\r%d%%" % p)
                #     sys.stdout.flush()
                offset_x = ele.multi_index[1] * window_size
                offset_y = ele.multi_index[0] * window_size
                # print(str(offset_x), str(offset_y))
                if stat == 'count':
                    count = 0
                    temp_matrix = target_matrix[offset_y:offset_y + window_size, offset_x:offset_x + window_size]
                    count = np.count_nonzero(temp_matrix)
                    # for z in xrange(window_size):
                    #     for w in xrange(window_size):
                    #         # print(str(offset_y + z), str(offset_x + w))
                    #         if target_matrix[offset_y + z][offset_x + w] == 1:
                    #             count += 1
                    # if as_perc == True:
                    #     count = round((100 * count) / (window_size * window_size))
                    # print(str(count))
                    join_matrix[ele.multi_index[0]][ele.multi_index[1]] = count

                elif stat == 'mean':
                    # for i, j in xrange(window_size):
                    #     total = 0
                    #     val = 0
                    #     if target_matrix[offset_x + z][offset_y + z] >= 0:
                    #         total += 1
                    #         val = val + target_matrix[offset_x + z][offset_y + z]
                    #     mean = int(val / total)
                    temp_matrix = target_matrix[offset_y:offset_y + window_size, offset_x:offset_x + window_size]
                    mean = np.mean(temp_matrix)
                    join_matrix[ele.multi_index[0]][ele.multi_index[1]] = mean

                elif stat == 'sum':
                    # for i, j in xrange(window_size):
                    #     total = 0
                    #     if target_matrix[offset_x + z][offset_y + z] >= 0:
                    #         total += target_matrix[offset_x + z][offset_y + z]
                    temp_matrix = target_matrix[offset_y:offset_y + window_size, offset_x:offset_x + window_size]
                    total = np.sum(temp_matrix)
                    join_matrix[ele.multi_index[0]][ele.multi_index[1]] = total

            ele.iternext()

        band = dst_out.GetRasterBand(1)
        band.WriteArray(join_matrix)

        dst_target = None
        dst_area = None
        dst_out = None

        return 0

    ##This function creates a Regional Unmixed Means dictionary with the same name of the original value raster and the *.RUM extension.
    #The procedure computes the mean values of any IMG-variable for a set of administrative regions. The means are also “unmixed”, i.e. specific for each crop mask or land cover class.
    #In this way, the image data become compatible with the other agro-statistical information (official areas/yields, CGMS-outputs,…) in a spatial and thematic sense.
    #The "unmixing" is realised by computing the simple mean of the subset of pixels which belongs to the concerned region and class (and repeating this for all region x class combinations).
    #More detailed HiRes land use maps such as CORINE, are first converted into a set of Area Fraction IMGs (AFIs), with the same resolution as the RS-images.
    #The AFI's express for each pixel the area fraction covered by the different classes. The real C-indicators can then be computed (AF-weighted means, with optional AF-thresholds).
    #@n
    #@param img The RS-Image file with the variable values (i.e. NDVI) [Mandatory]
    #@param afi_files The list with a set of Area Fraction IMGs (AFIs) [Mandatory]
    #@param admin_raster The regional administrative raster [Mandatory]
    #@param lut_file The lookup csv file between original regional codes (i.e. GAUL ADMIN_CODE) and MARSOP internal codes [Mandatory]
    #
    #@return Dictionary object
    #@n
    #@code
    #Example:
    #from rum_utility import RumObject
    #myRum = RumObject(img_template='<path_to_img>', glo_wnd='CHN', log_file_path='path_to_log_dir')
    #dict_rum = myRum.rum_spatial_aggregation(img=img, afi_files=afi_list, admin_raster=admin_rst, lut_file=admin_lut)
    #file_output = open(output_dir + '/' + os.path.basename(img)[:-4] + '.RUM', 'w')
    # #Write the RUM file
    #for row in dict_rum:
    #    row_sz = str(row['IDREGION']) + ';' + str(row['IDCOVER']) + ';' + str(row['METHOD']) + ';' + str(row['TRESHOLD']) + ';' \
    #             + str(row['SENSOR']) + ';' + str(row['VARIABLE']) + ';' + str(row['PERIOD']) + ';' + str(row['DAY']) + ';' + str(row['PERC1']) + ';' \
    #             + str(row['PERC2']) + ';' + str(row['VALUE']) + ';' + str(row['STDEV']) + '\n'
    #    file_output.write(row_sz)
    #    file_output.flush()
    #file_output.close()
    #@endcode
    def rum_spatial_aggregation(self, img='', afi_files=[], admin_raster='', lut_file=''):
        try:
            con = self._open_db_connection()
            header_dict = self._img_header_parser(img=img)
            flags = header_dict['flags']
            date = header_dict['date']
            days = header_dict['days']
            sensor_postfix = os.path.basename(img)[0]
            variable_postfix = os.path.basename(img)[:-4][len(os.path.basename(img)[:-4]) - 1:]
            sensor_id = ''
            variable_id = ''
            method = ''
            for s, ids in zip(self.sensors_dict['SENSOR'], self.sensors_dict['IDSENSOR']):
                if sensor_postfix == s:
                    sensor_id = str(ids)
                    break
            for v, idv in zip(self.variables_dict['VARIABLE'], self.variables_dict['IDVARIABLE']):
                if variable_postfix == v:
                    variable_id = str(idv)
                    break

            lut_file = open(lut_file, 'rb')
            reader = csv.reader(lut_file, delimiter=';')
            headers = reader.next()
            lut_dict = {}
            for h in headers:
                lut_dict[h] = []
            for row in reader:
                #check row
                is_present = False
                for h, v in zip(headers, row):
                    if h == 'ADM2_CODE' or h == 'IDREGION':
                        if v in lut_dict[h]:
                            is_present = True
                #if not present add it
                if not is_present:
                    for h, v in zip(headers, row):
                        lut_dict[h].append(v)

            lut_file.close()

            rum_dict_list = []
            rum_dict = {}

            dst_img = gdal.Open(img)
            dst_admin = gdal.Open(admin_raster)
            arr_img_orig = dst_img.ReadAsArray()
            #arr_img_no_flag = np.select([arr_img_orig not in flags], [arr_img_orig], -1)
            flags_mod = []
            for flag in flags:
                flags_mod.append(flag * float(header_dict['values_coeff']) + float(header_dict['values_offset']))
            flags_mod = np.array(flags_mod)

            arr_img = arr_img_orig * float(header_dict['values_coeff']) + float(header_dict['values_offset'])
            arr_img_noflag = np.where((np.in1d(np.ravel(arr_img), flags_mod)).reshape(arr_img.shape), 0.0, arr_img)

            arr_admin = dst_admin.ReadAsArray()

            for lut_id, idregion in zip(lut_dict['LUT_ID'], lut_dict['IDREGION']):

                if len(idregion) > 2:
                    #count += 1
                    # p = (100 * count) / float(len(admin_value_list_filtered))
                    # sys.stdout.write("\r%f %%" % p)
                    # sys.stdout.flush()

                    if self._glo_wnd == 'EUR':
                        res_list = self._get_optimized_tresholds(con, int(lut_id), id_cover)
                        optimized_treshold = int(res_list[0][2])
                    else:
                        optimized_treshold = -1

                    # admin_elements = np.select([arr_admin == int(lut_id)], [arr_admin], 0)
                    # indexes_list_t = np.transpose(np.nonzero(admin_elements))
                    # indexes_list = np.nonzero(admin_elements)

                    admin_mask = np.where(arr_admin == int(lut_id))

                    if np.any(admin_mask):
                        for afi_file in afi_files:
                            id_cover = os.path.basename(afi_file)[:-8]
                            dst_afi = gdal.Open(afi_file)
                            arr_afi = dst_afi.ReadAsArray()
                            for treshold in (0, 25, 50, 75, 100):
                                sigma_var_prod = 0.
                                sigma_afi = 0
                                linear_unmixing = 0.

                                arr_afi_admin = arr_afi[admin_mask]
                                if treshold > 0:
                                    arr_afi_treshold = np.where(arr_afi_admin >= treshold, arr_afi_admin, 0)
                                    sigma_afi = np.sum(arr_afi_treshold)
                                else:
                                    arr_afi_treshold = np.where(arr_afi_admin == 0, 1, arr_afi_admin)
                                    sigma_afi = np.sum(arr_afi_treshold[arr_afi_treshold > 1])

                                arr_img_noflag_admin = arr_img_noflag[admin_mask]

                                sigma_var_prod = np.sum(np.multiply(arr_img_noflag_admin, arr_afi_treshold))

                                # for inds in indexes_list:
                                #
                                #     if arr_afi[inds[0], inds[1]] >= treshold and arr_img[inds[0], inds[1]] not in flags_mod:
                                #         sigma_var_prod = sigma_var_prod + (arr_img[inds[0], inds[1]] * arr_afi[inds[0], inds[1]])
                                #         sigma_afi = sigma_afi + arr_afi[inds[0], inds[1]]
                                # for inds in indexes_list_t:
                                #
                                #     if arr_afi[inds[0], inds[1]] >= treshold:
                                #         sigma_var_prod_2 = sigma_var_prod_2 + (arr_img_noflag_2[inds[0], inds[1]] * arr_afi[inds[0], inds[1]])
                                #         sigma_afi_2 = sigma_afi_2 + arr_afi[inds[0], inds[1]]
                                #
                                # if sigma_afi_2 > 0:
                                #     linear_unmixing_2 = sigma_var_prod_2 / sigma_afi_2
                                # else:
                                #     linear_unmixing_2 = -999999.999

                                if sigma_afi > 0:
                                    linear_unmixing = sigma_var_prod / sigma_afi
                                else:
                                    linear_unmixing = -999999.999

                                rum_dict = {'IDREGION': idregion, 'IDCOVER': id_cover, 'METHOD': '2', 'TRESHOLD': treshold,
                                            'SENSOR': sensor_id, 'VARIABLE': variable_id, 'PERIOD': days, 'DAY': date, 'PERC1': '0.0', 'PERC2': '0.0', 'VALUE': linear_unmixing, 'STDEV': '0.0'}
                                rum_dict_list.append(rum_dict)

                            if optimized_treshold > 0:
                                treshold = optimized_treshold
                                sigma_var_prod = 0.
                                sigma_afi = 0
                                linear_unmixing = 0.

                                arr_afi_admin = arr_afi[admin_mask]
                                arr_afi_treshold = np.where(arr_afi_admin >= treshold, arr_afi_admin, 0)

                                arr_img_noflag_admin = arr_img_noflag[admin_mask]

                                sigma_var_prod = np.sum(np.multiply(arr_img_noflag_admin,arr_afi_treshold))
                                sigma_afi = np.sum(arr_afi_treshold)

                                if sigma_afi > 0:
                                    linear_unmixing = sigma_var_prod / sigma_afi
                                else:
                                    linear_unmixing = -999999.999

                                rum_dict = {'IDREGION': idregion, 'IDCOVER': id_cover, 'METHOD': '3', 'TRESHOLD': treshold, 'SENSOR': sensor_id,
                                            'VARIABLE': variable_id, 'PERIOD': days, 'DAY': date, 'PERC1': '0.0', 'PERC2': '0.0', 'VALUE': linear_unmixing, 'STDEV': '0.0'}
                                rum_dict_list.append(rum_dict)

            self._close_db_connection(con)
            self.write_rum(rum_dict_list,img)
            return rum_dict_list

        except Exception as ErrorDesc:
            self._log_messages("rum_spatial_aggregation...Error: " + str(ErrorDesc))

    def write_rum(self, rum_dict=[], img=''):
        file_output = open(img[:-4] + '.RUM', 'w')
        for row in rum_dict:
            row_sz = str(row['IDREGION']) + ';' + str(row['IDCOVER']) + ';' + str(row['METHOD']) + ';' + str(row['TRESHOLD']) + ';' + str(row['SENSOR']) + ';' + str(row['VARIABLE']) + ';' + str(row['PERIOD']) + ';' + str(row['DAY']) + ';' + str(row['PERC1']) + ';' + str(row['PERC2']) + ';' + str(row['VALUE']) + ';' + str(row['STDEV']) + '\n'
            file_output.write(row_sz)
            file_output.flush()

        file_output.close()

        return 0

    ##This function converts an image in a pseudo-image
    #
    #@param image_in The input image to convert
    #
    #@return 3 raster dataset: a values dataset and 2 coordinates datasets
    @staticmethod
    def img2pseudo(image_in='', template_pi='', nodata_value=0):

        nodata = nodata_value
        ds_rst_in = gdal.Open(image_in)
        geomatrix = ds_rst_in.GetGeoTransform()
        srs_in = osr.SpatialReference()
        srs_in.ImportFromWkt(ds_rst_in.GetProjection())
        value_matrix_in = ds_rst_in.ReadAsArray()

    ##This function calculate anomalies between two RS images,
    # one with actually values and one reference
    #
    #@param act_img The actually values image
    #@param ref_img The reference values image
    #@param flag_list A list of flag values
    def calculate_anomalies(self, act_img='', ref_img='', flag_list=[], no_data_val=999.0, out_img=''):
       try:
            header_dict = self._img_header_parser(img=act_img)
            if flag_list == []:
                flags = header_dict['flags']
            dst_img = gdal.Open(act_img)
            srs_in = dst_img.GetProjection()
            dst_img_ref = gdal.Open(ref_img)
            arr_img_orig = dst_img.ReadAsArray()
            arr_img_ref_orig = dst_img_ref.ReadAsArray()
            flags_mod = []
            for flag in flags:
                flags_mod.append(flag * float(header_dict['values_coeff']) + float(header_dict['values_offset']))
            flags_mod = np.array(flags_mod)
            arr_img_orig[arr_img_orig==20] = 255
            arr_img_ref_orig[arr_img_ref_orig==20] = 255
            arr_img = arr_img_orig * float(header_dict['values_coeff']) + float(header_dict['values_offset'])
            arr_img_ref = arr_img_ref_orig * float(header_dict['values_coeff']) + float(header_dict['values_offset'])
            arr_img_mask_flags = np.where((np.in1d(np.ravel(arr_img), flags_mod)).reshape(arr_img.shape))
            arr_img_ref_mask_flags = np.where((np.in1d(np.ravel(arr_img_ref), flags_mod)).reshape(arr_img_ref.shape))
            mask_arr_tot = np.concatenate([arr_img_mask_flags, arr_img_ref_mask_flags], axis=1)
            arr_subtract = np.subtract(arr_img, arr_img_ref)
            arr_anomalies = np.divide(arr_subtract, arr_img_ref) * 100
            arr_anomalies[tuple(map(tuple, mask_arr_tot))] = float(no_data_val)
            arr_anomalies[arr_anomalies==0.] = float(no_data_val)
            #read and create new raster
            gt = self.get_geomatrix(inraster=act_img)
            rows = dst_img.RasterYSize
            cols = dst_img.RasterXSize
            nodata = float(no_data_val)
            data_type = gdal.GDT_Float64
            driver = gdal.GetDriverByName('GTiff')
            dst_out = driver.Create(out_img, cols, rows, 1, data_type)
            dst_out.SetGeoTransform(gt)
            dst_out.SetProjection(srs_in)
            band = dst_out.GetRasterBand(1)
            band.WriteArray(arr_anomalies)
            band.SetNoDataValue(nodata)

       except Exception as ErrorDesc:
          print("calculate_anomalies...Error: " + str(ErrorDesc))


    def Byte2Real(self, act_img='',  flag_list=[], no_data_val=999.0, out_img=''):
        header_dict = self._img_header_parser(img=act_img)
        if flag_list == []:
            flags = header_dict['flags']
        dst_img = gdal.Open(act_img)
        srs_in = dst_img.GetProjection()
        arr_img_orig = dst_img.ReadAsArray()
        flags_mod = []
        for flag in flags:
            flags_mod.append(flag * float(header_dict['values_coeff']) + float(header_dict['values_offset']))
        flags_mod = np.array(flags_mod)
        arr_img = arr_img_orig * float(header_dict['values_coeff']) + float(header_dict['values_offset'])
        arr_img_noflag = np.where((np.in1d(np.ravel(arr_img), flags_mod)).reshape(arr_img.shape), 0.0, arr_img)
        gt = self.get_geomatrix(inraster=act_img)
        rows = dst_img.RasterYSize
        cols = dst_img.RasterXSize
        nodata = float(no_data_val)
        data_type = gdal.GDT_Float64
        driver = gdal.GetDriverByName('GTiff')
        dst_out = driver.Create(out_img, cols, rows, 1, data_type)
        dst_out.SetGeoTransform(gt)
        dst_out.SetProjection(srs_in)
        band = dst_out.GetRasterBand(1)
        print (str(arr_img_noflag.shape))
        band.WriteArray(arr_img_noflag)
        band.SetNoDataValue(nodata)

        return 0



    ##This function converts an pseudo-image in a image
    #
    #@param pseudo_in The input image to convert
    #@param x_in The input longitudes raster dataset
    #@param y_in The input latitudes raster dataset
    #
    #@return a raster dataset: original image
    @staticmethod
    def pseudo2img(pseudo_in='', x_in='', y_in='', nodata_value=0, output_raster='./original.tif'):

        srs = osr.SpatialReference()
        srs.ImportFromEPSG(4326)
        header_dict = RumObject._img_header_parser(pseudo_in)
        pixel_size = float(header_dict['master'][5])
        rows = int(header_dict['master'][2])
        cols = int(header_dict['master'][1])
        nodata = nodata_value
        ds_x_in = gdal.Open(x_in)
        ds_y_in = gdal.Open(y_in)
        ds_pseudo_in = gdal.Open(pseudo_in)
        ds_pseudo_in_band = ds_pseudo_in.GetRasterBand(1)
        ds_pseudo_in_data_type = ds_pseudo_in_band.DataType

        value_matrix_in = ds_pseudo_in.ReadAsArray()

        lon_matrix = ds_x_in.ReadAsArray()
        lat_matrix = ds_y_in.ReadAsArray()
        lon_matrix = np.where(lon_matrix > -181.0, lon_matrix, -180.0)
        lat_matrix = np.where(lat_matrix > -91.0, lat_matrix, 75.0)

        min_x = np.nanmin(lon_matrix)
        min_y = np.nanmin(lat_matrix)
        max_x = np.nanmax(lon_matrix)
        max_y = np.nanmax(lat_matrix)

        driver = gdal.GetDriverByName('GTiff')
        dst_ds = driver.Create(output_raster, cols, rows, 1, ds_pseudo_in_data_type)
        dst_ds.SetGeoTransform((min_x - (pixel_size/2), pixel_size, 0, max_y + pixel_size/2, 0, -pixel_size))
        dst_ds.SetProjection(srs.ExportToWkt())
        out_matrix = np.full((rows, cols), 255, dtype=np.byte)

        dx = np.rint((lon_matrix - min_x) / pixel_size)
        dx_cols_index = dx.astype(int)
        dy = np.rint((lat_matrix - min_y ) / pixel_size) + 1
        dy_rows_index = - dy.astype(int)
        indexes_matrix = (dy_rows_index, dx_cols_index)
        out_matrix[indexes_matrix] = value_matrix_in

        band = dst_ds.GetRasterBand(1)
        band.WriteArray(out_matrix)

    @staticmethod
    def _lonlat2index(lon, lat, pixel_size, minx, miny):
        delta_x = lon - minx
        delta_y = lat - miny
        row = int(delta_y / pixel_size)
        col = int(delta_x / pixel_size)

        return row, col

    @staticmethod
    def _modis_img_header_parser(img=''):

        header_dict = {'sensor': '', 'date': '', 'values_variable': '', 'values_offset': 0., 'values_coeff': 0.,
                       'flags': [], 'days': '', 'master': []}

        header_file = open(img[:-4] + '.hdr', 'r')
        for line in header_file.readlines():
            arr = line.split(' = ')
            if len(arr) > 1:
                param, value = line.split(' = ')
                if param == 'sensor type':
                    header_dict['sensor'] = value[:-1]
                if param == 'date':
                    header_dict['date'] = value[:-1]
                if param == 'days':
                    header_dict['days'] = value[:-1]
                if param == 'values':
                    values_arr = (str(value).replace('{', '').replace('}', '')).split(',')
                    header_dict['values_variable'] = values_arr[0]
                    header_dict['values_offset'] = values_arr[6]
                    header_dict['values_coeff'] = values_arr[7]
                if param == 'flags':
                    flags_arr = str(value).replace('{', '').replace('}', '').split(',')
                    for sz in flags_arr:
                        flag, desc = sz.split('=')
                        header_dict['flags'].append(int(flag))
                if param == 'master':
                    master_arr = str(value).replace('{', '').replace('}', '').split(',')
                    header_dict['master'] = master_arr
                if param == 'description':
                    header_dict.update({'description': value})
        header_file.close()

        return header_dict

    def _modis_img_header_writer(self, orig_img='', img='', comment='', proc=''):

        header_dict = {'description': '', 'samples': '', 'lines': '', 'bands': '1', 'file type': 'GeoTiff',
                       'data type': '', 'interleave': '',
                       'spatial_reference_system': '', 'values': '', 'flags': '', 'date': '', 'days': '',
                       'sensor type': '', 'comment': '', 'program': self.__program_name__}
        raster_info = self.get_raster_info(img)
        header_list = []
        gt = raster_info[0]
        cols = raster_info[1]
        rows = raster_info[2]
        top_left_x = gt[0]
        top_left_y = gt[3]
        pixel_size = math.fabs(gt[1])
        raster_proj = raster_info[3]
        data_type = raster_info[4]

        srs = osr.SpatialReference(wkt=raster_proj)
        if srs.IsProjected == 1:
            srs_name = srs.GetAttrValue('PROJCS')
        else:
            srs_name = srs.GetAttrValue('GEOGCS')

        header_file = orig_img[:-4] + '.hdr'
        f = open(header_file, 'r')
        for line in f.readlines()[1:]:
            param, value = line.split(' = ')
            if param == 'sensor type':
                header_dict['sensor type'] = value[:-1]
            if param == 'date':
                header_dict['date'] = value[:-1]
                if img[-9:-7] == '62':
                    header_dict['date'] = '1962' + str(value[4:-1])
            if param == 'days':
                header_dict['days'] = value[:-1]
            if param == 'values':
                header_dict['values'] = value[:-1]
            if param == 'flags':
                header_dict['flags'] = value[:-1]
        f.close()

        header_dict['samples'] = str(cols)
        header_dict['interleave'] = str('BAND')
        header_dict['data type'] = str(data_type)
        header_dict['lines'] = str(rows)
        variable_postfix = os.path.basename(orig_img)[:-4][len(os.path.basename(orig_img)[:-4]) - 1:]
        for v, idv in zip(self.variables_dict['VARIABLE'], self.variables_dict['DESCRIPTOR']):
            if variable_postfix == v:
                variable_id = str(idv)
                break
        if proc != '':
            header_dict['description'] = '{Time-series ' + variable_id + ' cut on ' + self._glo_wnd + ' + ' + str(
                proc) + '}'
        else:
            header_dict['description'] = '{Time-series ' + variable_id + ' cut on ' + self._glo_wnd + '}'

        header_dict['spatial_reference_system'] = '{' + srs_name + ', 1, 1, ' + str(top_left_x) + ', ' + str(
            top_left_y) + ', ' + str(pixel_size) + ', ' + str(pixel_size) + '}'
        for key in self._arr_hdr_template:
            sz = key + ' = ' + header_dict[key]
            header_list.append(sz)

        return header_list

    @staticmethod
    def _img_header_parser(img=''):

        header_dict = {'sensor': '', 'date': '', 'values_variable': '', 'values_offset': 0., 'values_coeff': 0., 'flags': [], 'days': '', 'master': []}

        header_file = open(img[:-4] + '.hdr', 'r')
        for line in header_file.readlines()[0:19]:
            arr = line.split(' = ')
            if len(arr) > 1:
                param, value = line.split(' = ')
                if param == 'sensor type':
                    header_dict['sensor'] = value[:-1]
                if param == 'date':
                    header_dict['date'] = value[:-1]
                if param == 'days':
                    header_dict['days'] = value[:-1]
                if param == 'values':
                    values_arr = (str(value).replace('{','').replace('}','')).split(',')
                    header_dict['values_variable'] = values_arr[0]
                    header_dict['values_offset'] = values_arr[6]
                    header_dict['values_coeff'] = values_arr[7]
                if param == 'flags':
                    flags_arr = str(value).replace('{','').replace('}','').split(',')
                    for sz in flags_arr:
                        flag, desc = sz.split('=')
                        header_dict['flags'].append(int(flag))
                if param == 'master':
                    master_arr = str(value).replace('{','').replace('}','').split(',')
                    header_dict['master'] = master_arr
                if param == 'description':
                    header_dict.update({'description': value})
        header_file.close()

        return header_dict

    def _img_header_writer(self, orig_img='', img='', comment='', proc=''):

        header_dict = {'description': '', 'samples': '', 'lines': '', 'bands': '1', 'file type': 'GeoTiff', 'data type': '', 'interleave': '',
                       'spatial_reference_system': '', 'values': '', 'flags': '', 'date': '', 'days': '', 'sensor type': '', 'comment': '', 'program': self.__program_name__}
        raster_info = self.get_raster_info(img)
        header_list = []
        gt = raster_info[0]
        cols = raster_info[1]
        rows = raster_info[2]
        top_left_x = gt[0]
        top_left_y = gt[3]
        pixel_size = math.fabs(gt[1])
        raster_proj = raster_info[3]
        data_type = raster_info[4]

        srs = osr.SpatialReference(wkt=raster_proj)
        if srs.IsProjected == 1:
            srs_name = srs.GetAttrValue('PROJCS')
        else:
            srs_name = srs.GetAttrValue('GEOGCS')

        header_file = orig_img[:-4] + '.hdr'
        f = open(header_file, 'r')
        for line in f.readlines()[1:]:
            param, value = line.split(' = ')
            if param == 'sensor type':
                header_dict['sensor type'] = value[:-1]
            if param == 'date':
                header_dict['date'] = value[:-1]
            if param == 'days':
                header_dict['days'] = value[:-1]
            if param == 'values':
                header_dict['values'] = value[:-1]
            if param == 'flags':
                header_dict['flags'] = value[:-1]
        f.close()

        header_dict['samples'] = str(cols)
        header_dict['interleave'] = str('BAND')
        header_dict['data type'] = str(data_type)
        header_dict['lines'] = str(rows)
        variable_postfix = os.path.basename(orig_img)[:-4][len(os.path.basename(orig_img)[:-4]) - 1:]
        for v, idv in zip(self.variables_dict['VARIABLE'], self.variables_dict['DESCRIPTOR']):
            if variable_postfix == v:
                variable_id = str(idv)
                break
        if proc != '':
            header_dict['description'] = '{Time-series ' + variable_id + ' cut on ' + self._glo_wnd + ' + ' + str(proc) + '}'
        else:
            header_dict['description'] = '{Time-series ' + variable_id + ' cut on ' + self._glo_wnd + '}'

        header_dict['spatial_reference_system'] = '{' + srs_name + ', 1, 1, ' + str(top_left_x) + ', ' + str(top_left_y) + ', ' + str(pixel_size) + ', ' + str(pixel_size) + '}'
        for key in self._arr_hdr_template:
            sz = key + ' = ' + header_dict[key]
            header_list.append(sz)

        return header_list

    @staticmethod
    def _get_extent(gt, cols, rows):

        ext = []
        xarr = [0, cols]
        yarr = [0, rows]

        for px in xarr:
            for py in yarr:
                x = gt[0] + (px * gt[1]) + (py * gt[2])
                y = gt[3] + (px * gt[4]) + (py * gt[5])
                ext.append([x, y])
                #print x, y
            yarr.reverse()

        return ext

    @staticmethod
    def _reproject_coords(coords, src_srs, tgt_srs):

        trans_coords = []
        transform = osr.CoordinateTransformation(src_srs, tgt_srs)
        for x, y in coords:
            x, y, z = transform.TransformPoint(x, y)
            trans_coords.append([x, y])

        return trans_coords

    @staticmethod
    def _world2pixel(geomatrix, x, y):

        ulX = geomatrix[0]
        ulY = geomatrix[3]
        xDist = geomatrix[1]
        yDist = math.fabs(geomatrix[5])
        col_pixel = int((x - ulX) / xDist)
        row_pixel = int((ulY - y) / yDist)

        return col_pixel, row_pixel

    def _open_db_connection(self):

        con = cx_Oracle.connect(self._user + '/'
                                + self._pwd + '@'
                                + self._host + '/'
                                + self._service_name)

        return con

    def _close_db_connection(self, connection):

        connection.close()

    def _get_optimized_tresholds(self, conn, idregion, idcover):
        cur = conn.cursor()
        cur.prepare("select distinct s.idregion, s.idcover, t.value \
                    from " + self._schema + "." + self._tresholds_table + " t, " + self._schema + '.' + self._region_table + " s \
                    where t.idthreshold = s.idthreshold \
                        and s.idregion = :idregion \
                        and s.idcover = :idcover \
                        and t.value not in (0, 25, 50, 75, 100)")

        cur.execute(None, {'idregion': str(idregion),'idcover': str(idcover)})
        res = cur.fetchall()
        cur.close()

        return res
