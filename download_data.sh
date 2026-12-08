#!/bin/bash
set -e
data_type=instantane

wget -q https://donnees.roulez-eco.fr/opendata/$data_type
unzip -q -o $data_type
rm $data_type

mv PrixCarburants* data.xml
