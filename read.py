#!/usr/bin/env python3

import os
import sys
import os.path
from lxml import etree
import json
import numpy as np
import logging
from datetime import datetime, timedelta

# Quiet unless something is wrong: cron mails any output
logging.basicConfig(level=logging.WARNING)

MIN_STATIONS = 5000  # France has ~10k; fewer means a broken download


def get_stations():
    with open('stations.json') as h:
        j = json.load(h)
    stations = dict()
    for h in j['elements']:
        id = h['tags']['ref:FR:prix-carburants']
        name = h['tags'].get('name')
        if name is None:
            name = h['tags'].get('brand')
        if name is None:
            name = h['tags'].get('operator')
        lat = h.get('lat')
        lon = h.get('lon')
        if lat is None:
            lat = h['center']['lat']
        if lon is None:
            lon = h['center']['lon']
        stations[id] = {'name': name, 'lat': lat, 'lon': lon}
    return stations


class JsData():
    def __init__(self):
        self.directory = "json"
        if not os.path.exists(self.directory):
            os.mkdir(self.directory)

    def write_markers(self, addressPoints, data_time):
        # Write then rename, so visitors never load a half-written file
        path = os.path.join(self.directory, "address_points.js")
        with open(path + ".tmp", "w") as h:
            h.write("var dataTime=%s;\nvar addressPoints=" % json.dumps(data_time))
            json.dump(addressPoints, h, separators=(',', ':'))
        os.replace(path + ".tmp", path)


def get_coords(pdv, stations):
    id = get_id(pdv)
    if id in stations:
        return stations[id]['lat'], stations[id]['lon'], stations[id]['name']
    try:
        latitude = float(pdv.get('latitude'))
        longitude = float(pdv.get('longitude'))

        # sometimes latitude and longitude are switch
        if latitude < longitude:
            latitude, longitude = longitude, latitude

        # sometimes coordinate are already in WGS84
        if latitude > 100 or latitude < -100:
            latitude = latitude / 100000
            longitude = longitude / 100000
    except:
        latitude, longitude = '', ''

    return latitude, longitude, None


def get_id(pdv):
    return pdv.get('id')


def get_children(pdv):
    prices = {}
    dates = {}  # fuel -> 'YYYY-MM-DD' of its last price update
    sold_out = []
    city = ''

    for child in pdv:
        if child.tag == "prix":
            prices[child.get('nom')] = float(child.get('valeur'))
            dates[child.get('nom')] = child.get('maj').split(' ')[0]

        if child.tag == "rupture":
            sold_out.append(child.get('nom'))

        if child.tag == "ville":
            # Sometimes ville is empty
            city = child.text.title() if child.text else None

    return prices, city, sold_out, dates


def parse_xml(filename):
    output = JsData()

    tree = etree.parse(filename)
    addressPoints = []

    stations = get_stations()

    for pdv in tree.xpath('/pdv_liste/pdv'):
        addressPoint = []
        latitude, longitude, brand = get_coords(pdv, stations)
        fuels, city, sold_out, dates = get_children(pdv)

        if latitude and longitude and fuels:
            addressPoint.append(latitude)
            addressPoint.append(longitude)
            addressPoint.append(city)
            addressPoint.append(fuels)
            addressPoint.append(brand)
            addressPoint.append(dates)

            addressPoints.append(addressPoint)

    if len(addressPoints) < MIN_STATIONS:
        logging.error("only %d stations, keeping the previous data", len(addressPoints))
        sys.exit(1)

    # Newest price in the file: tells whether the government data itself is fresh
    data_time = max(tree.xpath('/pdv_liste/pdv/prix/@maj'))
    if datetime.strptime(data_time, "%Y-%m-%d %H:%M:%S") < datetime.now() - timedelta(days=1):
        logging.warning("government data is old: newest price is from %s", data_time)

    reject_outliers_prices(addressPoints)
    output.write_markers(addressPoints, data_time[:16])


def reject_outliers_prices(addressPoints, reject_factor=10):
    """ Filter outliers price from addressPoints using standard
        deviation and mean.

        reject condition: abs(price - mean) > reject_factor * std

        :param addressPoints: address point list
        :param reject_factor: used in reject condition
    """
    # extract all fuel price by fuel Id in a dict like
    # {'E10': [1.604, 1.602, ...], ...}
    fuelPrices = {}
    for address in addressPoints:
        for fuelId, price in iter(address[3].items()):
            if fuelId not in fuelPrices:
                fuelPrices[fuelId] = [price]  # first entry
            else:
                fuelPrices[fuelId].append(price)

    # compute mean and standard deviation for all fuel Id
    fuelMeanStd = {}
    for fuelId, prices in iter(fuelPrices.items()):
        fuelMeanStd[fuelId] = {
            'mean': np.mean(prices),
            'std': np.std(prices)
        }

    # now we can filter previous result
    for address in addressPoints:
        for fuelId in list(address[3]):
            if abs(address[3][fuelId] - fuelMeanStd[fuelId]['mean']) > reject_factor * fuelMeanStd[fuelId]['std']:
                logging.info('rejecting fuel price: %s=%f (mean=%f, std=%f)', fuelId,
                             address[3][fuelId], fuelMeanStd[fuelId]['mean'], fuelMeanStd[fuelId]['std'])
                # remove the entry
                del address[3][fuelId]


if __name__ == "__main__":
    parse_xml("data.xml")
