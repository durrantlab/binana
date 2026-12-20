export pdb=${1}
mkdir ${pdb}
cd ${pdb}
~/download_pdb.bash ${pdb}

grep HETATM ${pdb}.pdb > lig.pdb
grep -v HETATM ${pdb}.pdb > recep.pdb

echo "python3 ../run_binana.py -receptor metal_coordination/${pdb}/recep.pdb -ligand metal_coordination/${pdb}/lig.pdb -output_dir ./cli_example_output/; cd cli_example_output; vmd -e state.vmd"
