# ===== cell 0 (code #1) =====
import os
import json
import random
import matplotlib.pyplot as plt
import networkx as nx
import copy
import numpy as np
from matplotlib.backends.backend_pdf import PdfPages

# ===== cell 1 (code #2) =====
uml_path = r'inputs/company_inputs/TUML_class_diagram.json'  # Path to the Temporal UML Class Model file in JSON format.
data_path = r'inputs/company_inputs/data_characteristics.json'  # Path to the data characteristics file
query_path = r'inputs/company_inputs/query_frequencies.json' # Path to the query frequencies file for each workload


# ===== cell 2 (code #3) =====
def read_uml_class_data(file_path):
    edges = {}
    vertices = {}
    try:
        with open(file_path, 'r') as file:
            # Load the entire file as a JSON array
            json_data_list = json.load(file)
            for json_data in json_data_list:
                if json_data['uml_entity_type'] == 'class':
                    json_data.pop('uml_entity_type')
                    vertices[json_data['class_name']] = json_data
                elif json_data['uml_entity_type'] == 'relation':
                    json_data.pop('uml_entity_type')
                    edges[json_data['relation_name']] = json_data
    except FileNotFoundError:
        print(f"File '{file_path}' not found")
    except json.JSONDecodeError as e:
        print(f"Error decoding JSON: {e}")
    return (vertices, edges)


# ===== cell 3 (code #4) =====
def read_params(file_path):
    
    with open(file_path, 'r') as json_file:
        try:
            data = json.load(json_file)
        except json.JSONDecodeError as e:
            print(f"Error decoding JSON in {filename}: {e}")
    return data

# ===== cell 4 (code #5) =====
def read_params2(file_path):
    
    with open(file_path, 'r') as json_file:
        try:
            data = json.load(json_file)
        except json.JSONDecodeError as e:
            print(f"Error decoding JSON in {filename}: {e}")
    return data

# ===== cell 5 (code #6) =====
uml_data = read_uml_class_data(uml_path)
params = read_params(query_path)
params2 = read_params2(data_path)
vertices = uml_data[0]
edges = uml_data[1]

# ===== cell 6 (code #7) =====
def get_referencing_cost(relation_name, main_class_name, other_class_name):
    Avg = params2[f"Avg(({main_class_name},{other_class_name}), {relation_name})"]
    read_frequency = params[f"q_{relation_name}_{main_class_name}"]
    if 'temporal' in edges[relation_name]:
        Avg_TempInst = params2[f"AvgTempInst({relation_name})"]
    else:
       Avg_TempInst = 1
    
    cost = float(Avg) * float(Avg_TempInst)  * float(read_frequency)
    return cost

# ===== cell 7 (code #8) =====
def get_denormalization_cost(relation_name, main_class_name, other_class_name):
    r = edges[relation_name]
    node = vertices[main_class_name]
    #Avg = r[f"avg({main_class_name},{other_class_name})"]
    Avg = params2[f"Avg(({main_class_name},{other_class_name}), {relation_name})"]
    update_frequency = params[f"u_{main_class_name}"]
    if 'temporal' in node:
       Avg_TempInst = params2[f"AvgTempInst({main_class_name})"]
    else:
       Avg_TempInst = 1 
    cost = (1 + float(Avg) * float(Avg_TempInst)) * float(update_frequency)
    return cost

# ===== cell 8 (code #9) =====
def map_relationship_to_edge(relation, main_class_name, second_class_name):
    main_vertex = vertices[main_class_name]
    rel = edges[relation]
    r_name = rel['relation_name']
    cost_q_r_second_class = get_referencing_cost(relation, second_class_name, main_class_name)
    cost_u_main_class = get_denormalization_cost(relation, main_class_name, second_class_name)
    if cost_u_main_class >= cost_q_r_second_class:
        key = f"{r_name},Ref"
        if key in graph_result:
           r_name = r_name + "2"
        graph_result[f"{r_name},Ref"] = {'src': main_class_name, 'dest': second_class_name}
    else:
        new_vertex = f'tmp_{main_class_name}_{r_name}_{second_class_name}'
        key = f"{r_name},Denorm_all"
        if key in graph_result:
           r_name = r_name + "2"
        graph_result[f"{r_name},Denorm_all"] = {'src': main_class_name, 'dest': new_vertex}
        graph_result[f"{r_name},Denorm_key"] = {'src': second_class_name, 'dest': new_vertex}

# ===== cell 9 (code #10) =====
def map_to_table_fuction(vertext, cassandra_tables):
    table = {'partKey': [], 'CKey': [], 'NonKeyCols': set()}
    node = vertices[vertext]
    partKey = node['pk']
    table['partKey'].append(f"{node['pk']}: {node['properties'][node['pk']]['type']}")
    columns = node['properties']
    for col in columns:
        if col == partKey:  # Skip the partKey column
            continue
        col_properties = columns[col]
        col_type = col_properties.get('type', 'Unknown')  # Default to 'Unknown' if type is not found
        if ('temporal' not in col_properties) and (col not in table['partKey']):
            table['NonKeyCols'].add(f"{col}: {col_type}")  # Add the column and its type
        if 'temporal' in col_properties:
            if col_properties['dur'] == 'durable':
                udt_set = f"{col}: set<frozen <{{{col}: {col_type}, {col}_StartTime: Date, {col}_EndTime: Date}}>>"
                table['NonKeyCols'].add(udt_set)
            elif col_properties['dur'] == 'instantaneous':
                udt_set = f"{col}: set<frozen <{{{col}: {col_type}, f'{col}_TimePoint: Date'}}>>"
                table['NonKeyCols'].add(udt_set)
    if 'temporal' in node:
        if node['dur'] == 'instantaneous' and node['freq'] == 'single':
            table['NonKeyCols'].add(f"{vertext}_TimePoint:Date")
        if node['dur'] == 'instantaneous' and node['freq'] == 'intermittent':
            table['CKey'].append(f"{vertext}_TimePoint: Date")
        if node['dur'] == 'durable' and node['freq'] == 'single':
            table['NonKeyCols'].add(f"{vertext}_StartTime: Date")
            table['NonKeyCols'].add(f"{vertext}_EndTime: Date")
        if node['dur'] == 'durable' and node['freq'] == 'intermittent':
            table['CKey'].append(f"{vertext}_StartTime: Date")
            table['NonKeyCols'].add(f"{vertext}_EndTime: Date")    
    cassandra_tables[vertext] = table

# ===== cell 10 (code #11) =====
def temporal_denormalization_fuction(v_i, v_k, e_keyAtt):
    relation_name = e_keyAtt.split('_')[1]
    relation = edges[relation_name]
    columns = relation.get('properties', {})
    dur = relation['temporal']['dur']
    freq = relation['temporal']['freq']
    new_partKey = cassandra_ref_tables[v_k]['partKey']
    new_CKey = cassandra_ref_tables[v_i]['partKey']
    v_i_non_key_cols = cassandra_ref_tables[v_i]['NonKeyCols']
    table = {'partKey': [], 'CKey': [], 'NonKeyCols': []}
    if dur == 'instantaneous' and freq == 'single':
        table['partKey'] += new_partKey
        table['CKey'] += new_CKey
        table['NonKeyCols'].append(f'{relation_name}_TimePoint: Date')
        table['NonKeyCols'] += v_i_non_key_cols
        v_i_CKey = cassandra_ref_tables[v_i]['CKey']
        table['NonKeyCols'] += v_i_CKey
        #cassandra_tables[e_keyAtt] = table
    elif dur == 'instantaneous' and freq == 'intermittent':
        table['partKey'] += new_partKey
        table['CKey'] += new_CKey
        table['CKey'].append(f'{relation_name}_TimePoint: Date')
        table['NonKeyCols'] += v_i_non_key_cols
        v_i_CKey = cassandra_ref_tables[v_i]['CKey']
        table['NonKeyCols'] += v_i_CKey
        #cassandra_tables[e_keyAtt] = table
    elif dur == 'durable' and freq == 'single':
        table['partKey'] += new_partKey
        table['CKey'] += new_CKey
        table['NonKeyCols'].append(f'{relation_name}_StartTime: Date')
        table['NonKeyCols'].append(f'{relation_name}_EndTime: Date')
        table['NonKeyCols'] += v_i_non_key_cols
        v_i_CKey = cassandra_ref_tables[v_i]['CKey']
        table['NonKeyCols'] += v_i_CKey
        #cassandra_tables[e_keyAtt] = table
    elif dur == 'durable' and freq == 'intermittent':
        table['partKey'] += new_partKey
        table['CKey'] += new_CKey
        table['CKey'].append(f'{relation_name}_StartTime: Date')
        table['NonKeyCols'].append(f'{relation_name}_EndTime: Date')
        table['NonKeyCols'] += v_i_non_key_cols
        v_i_CKey = cassandra_ref_tables[v_i]['CKey']
        table['NonKeyCols'] += v_i_CKey
        #cassandra_tables[e_keyAtt] = table
    if columns:
        for col, col_properties in columns.items():
            col_type = col_properties.get('type', 'Unknown')  # Default to 'Unknown'
            table['NonKeyCols'].append(f"{col}: {col_type}")
    cassandra_tables[e_keyAtt] = table

# ===== cell 11 (code #12) =====
def non_temporal_denormalization_fuction(v_i, v_k, e_keyAtt):
    relation_name = e_keyAtt.split('_')[1]
    relation = edges[relation_name]
    columns = relation.get('properties', {})
    new_partKey = cassandra_ref_tables[v_k]['partKey']
    new_CKey = cassandra_ref_tables[v_i]['partKey']
    v_i_CKey = cassandra_ref_tables[v_i]['CKey']
    v_i_non_key_cols = cassandra_ref_tables[v_i]['NonKeyCols']
    table = {'partKey': [], 'CKey': [], 'NonKeyCols': []}
    table['partKey'] += new_partKey
    table['CKey'] += new_CKey
    table['NonKeyCols'] += v_i_non_key_cols
    table['NonKeyCols'] += v_i_CKey
    if columns:
        for col, col_properties in columns.items():
            col_type = col_properties.get('type', 'Unknown')  # Default to 'Unknown'
            table['NonKeyCols'].append(f"{col}: {col_type}")
    cassandra_tables[e_keyAtt] = table

# ===== cell 12 (code #13) =====
def get_incoming_edges(vertex):
    edge_list = []
    for item in graph_result:
        if graph_result[item]['dest'] == vertex:
            edge_list.append(item)
    return edge_list

# ===== cell 13 (code #14) =====
def temporal_referencing_fuction(relation_name, src_node, dest_node):
    relation = edges[relation_name]
    columns = relation.get('properties', {})
    if src_node == edges[relation_name]['lSide']:
        cardinality = edges[relation_name]['lC']
    elif src_node == edges[relation_name]['rSide']:
        cardinality = edges[relation_name]['rC']
    if cardinality == '1':
        partkey = cassandra_tables[src_node]['partKey']
        cassandra_tables[dest_node]['NonKeyCols'].update(partkey)
    if cardinality == '*':
                # Prepare additional columns from 'properties'
        properties_columns = ", ".join(
            f"{col}: {col_props.get('type', 'Unknown')}"
            for col, col_props in columns.items()
        )
        if edges[relation_name]['temporal']['dur'] == 'instantaneous':
            partkey = cassandra_tables[src_node]['partKey'][0]
            partkey_name = partkey.split(":")[0]
            partkey_type = partkey.split(":")[1]
            udt_set = (
                f"{relation_name}_{partkey_name}: set<frozen <{{"
                f"{partkey_name}: {partkey_type}, {src_node}_TimePoint: Date"
                f"{', ' + properties_columns if properties_columns else ''}"
                f"}}>>"
            )
            cassandra_tables[dest_node]['NonKeyCols'].add(udt_set)
            
            #udt_set = f"{relation_name}_{partkey_name} set<frozen <{{{partkey}: {partkey_type} , {src_node}_TimePoint: Date}}>>"
            #cassandra_tables[dest_node]['NonKeyCols'].add(udt_set)
        elif edges[relation_name]['temporal']['dur'] == 'durable':
            partkey = cassandra_tables[src_node]['partKey'][0]
            partkey_name = partkey.split(":")[0]
            partkey_type = partkey.split(":")[1]
            udt_set = (
                f"{relation_name}_{partkey_name}: set<frozen <{{"
                f"{partkey_name}: {partkey_type}, {src_node}_StartTime: Date, {src_node}_EndTime: Date"
                f"{', ' + properties_columns if properties_columns else ''}"
                f"}}>>"
            )
            cassandra_tables[dest_node]['NonKeyCols'].add(udt_set)
            #udt_set = f"{relation_name}_{partkey_name} set<frozen <{{{partkey_name}: {partkey_type}, {src_node}_StartTime: Date, {src_node}_EndTime: Date}}>>"
            #cassandra_tables[dest_node]['NonKeyCols'].add(udt_set)

# ===== cell 14 (code #15) =====
def non_temporal_referencing_fuction(relation_name, src_node, dest_node):
    relation = edges[relation_name]
    columns = relation.get('properties', {})
    cardinality = 1
    if src_node == edges[relation_name]['lSide']:
        cardinality = edges[relation_name]['lC']
    elif src_node == edges[relation_name]['rSide']:
        cardinality = edges[relation_name]['rC']
    partkey = cassandra_tables[src_node]['partKey'][0]
    if cardinality == '1':
        cassandra_tables[dest_node]['NonKeyCols'].add(partkey)
    if cardinality == '*':
        properties_columns = ", ".join(
            f"{col}: {col_props.get('type', 'Unknown')}"
            for col, col_props in columns.items()
        )
        partkey_name = partkey.split(":")[0]
        partkey_type = partkey.split(":")[1]
        if properties_columns:
            udt_set = (
                f"{relation_name}_{partkey_name} set<frozen <{{"
                f"{partkey_name}: {partkey_type}"
                f"{', ' + properties_columns}"
                f"}}>>"
            )
            cassandra_tables[dest_node]['NonKeyCols'].add(udt_set)
        else:
            udt_set = f"{partkey_name}: set<{partkey_type}>"
            cassandra_tables[dest_node]['NonKeyCols'].add(udt_set)

# ===== cell 15 (code #16) =====
def my_draw_networkx_edge_labels(
    G,
    pos,
    edge_labels=None,
    label_pos=0.5,
    font_size=10,
    font_color="k",
    font_family="sans-serif",
    font_weight="normal",
    alpha=None,
    bbox=None,
    horizontalalignment="center",
    verticalalignment="center",
    ax=None,
    rotate=True,
    clip_on=True,
    rad=0):
    
    if ax is None:
        ax = plt.gca()
    if edge_labels is None:
        labels = {(u, v): d for u, v, d in G.edges(data=True)}
    else:
        labels = edge_labels
    text_items = {}
    for (n1, n2), label in labels.items():
        (x1, y1) = pos[n1]
        (x2, y2) = pos[n2]
        (x, y) = (
            x1 * label_pos + x2 * (1.0 - label_pos),
            y1 * label_pos + y2 * (1.0 - label_pos),
        )
        pos_1 = ax.transData.transform(np.array(pos[n1]))
        pos_2 = ax.transData.transform(np.array(pos[n2]))
        linear_mid = 0.5*pos_1 + 0.5*pos_2
        d_pos = pos_2 - pos_1
        rotation_matrix = np.array([(0,1), (-1,0)])
        ctrl_1 = linear_mid + rad*rotation_matrix@d_pos
        ctrl_mid_1 = 0.5*pos_1 + 0.5*ctrl_1
        ctrl_mid_2 = 0.5*pos_2 + 0.5*ctrl_1
        bezier_mid = 0.5*ctrl_mid_1 + 0.5*ctrl_mid_2
        (x, y) = ax.transData.inverted().transform(bezier_mid)

        if rotate:
            # in degrees
            angle = np.arctan2(y2 - y1, x2 - x1) / (2.0 * np.pi) * 360
            # make label orientation "right-side-up"
            if angle > 90:
                angle -= 180
            if angle < -90:
                angle += 180
            # transform data coordinate angle to screen coordinate angle
            xy = np.array((x, y))
            trans_angle = ax.transData.transform_angles(
                np.array((angle,)), xy.reshape((1, 2))
            )[0]
        else:
            trans_angle = 0.0
        # use default box of white with white border
        if bbox is None:
            bbox = dict(boxstyle="round", ec=(1.0, 1.0, 1.0), fc=(1.0, 1.0, 1.0))
        if not isinstance(label, str):
            label = str(label)  # this makes "1" and 1 labeled the same

        t = ax.text(
            x,
            y,
            label,
            size=font_size,
            color=font_color,
            family=font_family,
            weight=font_weight,
            alpha=alpha,
            horizontalalignment=horizontalalignment,
            verticalalignment=verticalalignment,
            rotation=trans_angle,
            transform=ax.transData,
            bbox=bbox,
            zorder=1,
            clip_on=clip_on,
        )
        text_items[(n1, n2)] = t
    ax.tick_params(
        axis="both",
        which="both",
        bottom=False,
        left=False,
        labelbottom=False,
        labelleft=False,
    )
    return text_items

# ===== cell 16 (code #17) =====
def draw_graph(edge_list):
    G = nx.DiGraph()
    G.add_edges_from(edge_list)
    pos=nx.spring_layout(G,seed=16, k=2)
    plt.figure(figsize=(12,8))
    nx.draw_networkx_nodes(G, pos, node_color='tomato')
    nx.draw_networkx_labels(G, pos, font_size=7)
    curved_edges = [edge for edge in G.edges() if reversed(edge) in G.edges()]
    straight_edges = list(set(G.edges()) - set(curved_edges))
    nx.draw_networkx_edges(G, pos, edgelist=straight_edges)
    arc_rad = 0.73
    nx.draw_networkx_edges(G, pos, edgelist=curved_edges, connectionstyle=f'arc3, rad = {arc_rad}')
    edge_weights = nx.get_edge_attributes(G,'w')
    curved_edge_labels = {edge: edge_weights[edge] for edge in curved_edges}
    straight_edge_labels = {edge: edge_weights[edge] for edge in straight_edges}
    my_draw_networkx_edge_labels(G, pos, edge_labels=curved_edge_labels,rad = arc_rad, font_size=6, font_color='blue',)
    nx.draw_networkx_edge_labels(G, pos, edge_labels=straight_edge_labels, font_size=8, font_color='blue')
    plt.axis('off')
    pdf_pages = PdfPages('graph.pdf')
    pdf_pages.savefig(plt.gcf())
    pdf_pages.close()
    plt.show()

# ===== cell 17 (code #18) =====
def create_graph_list(graph_result):
    edge_list = []
    for i in graph_result:
        r1 = f"{i.split(',')[0][:1]}"
        tmp = i.split(',')[1]
        if '_' in tmp:
            r2 = f"{tmp.split('_')[0][:1]}_{tmp.split('_')[1][:1]}"
        else:
            r2 = f"{tmp[:1]}"
        relation = f"{r1},{tmp}"
        dest = graph_result[i]['dest']
        if 'tmp' in graph_result[i]['dest']:
            dest = graph_result[i]['dest'][4:]
            if '_' in dest:
                dest = f"{dest.split('_')[0][:1]}_{dest.split('_')[1][:1]}_{dest.split('_')[2][:1]}"
        else:
            dest = f"{dest[:1]}"
        item = (graph_result[i]['src'][:1], dest, {'w': relation} )
        edge_list.append(item)
    return edge_list

# ===== cell 18 (code #19) =====
def print_tables_schema(cassandra_table):
    print("-" * 50)
    print("Cassnadra Tables: ")
    print("-" * 50)
    for item in cassandra_table:
        print(f"{item} : {cassandra_table[item]}\n")

# ===== cell 19 (code #20) =====
import re

# Mapping function for input types to Cassandra types
def map_to_cassandra_type(input_type):
    type_mapping = {
        "STRING": "TEXT",
        "INTEGER": "INT",
        "FLOAT": "FLOAT",
        "DATE": "DATE",
        "BOOLEAN": "BOOLEAN" 
    }
    return type_mapping.get(input_type.upper(), "TEXT")  # Default to TEXT

def create_cql_code(tables):
    cql_commands = []
    user_defined_types = {}  # To track user-defined types (UDTs)

    # Function to parse column type from the input string
    def parse_column_and_type(col):
        set_match = re.search(r'set<\s*(.+?)\s*>', col, re.IGNORECASE)
        if set_match:
            inner_type = set_match.group(1).strip()  # Extract the type inside SET<>
            cassandra_inner_type = map_to_cassandra_type(inner_type)  # Map to a valid Cassandra type
            col_name = col.split(":")[0].strip() if ":" in col else None
            return col_name, f"SET<{cassandra_inner_type}>"
        
        if ":" in col:
            col_name, col_type = map(str.strip, col.split(":", 1))
            return col_name, map_to_cassandra_type(col_type)
        return col, "TEXT"  # Default to TEXT if no type is provided

    # Iterate through each table in the provided data
    for table_name, table_info in tables.items():
        part_key = table_info['partKey']
        c_key = table_info['CKey']
        non_key_cols = table_info['NonKeyCols']

        # Step 1: Handle creating UDTs for frozen types
        for col in non_key_cols:
            match = re.search(r'set<frozen <\{(.*)\}>>', col)
            if match:
                # Extract attributes from the frozen set
                frozen_attributes = match.group(1).split(", ")
                #udt_name = col.split()[0]  # Use the column name as the UDT name
                udt_name = col.replace(":", "").split()[0]
                # If this UDT hasn't been created yet, create it
                if udt_name not in user_defined_types:
                    cql_commands.append(f"CREATE TYPE IF NOT EXISTS {udt_name} (")

                    # Add each attribute with its Cassandra type
                    for attribute in frozen_attributes:
                        attr_name, attr_type = parse_column_and_type(attribute)
                        cql_commands.append(f"  {attr_name} {attr_type},")

                    # Remove the trailing comma from the last line
                    cql_commands[-1] = cql_commands[-1].rstrip(',')
                    cql_commands.append(");")

                    # Register the UDT
                    user_defined_types[udt_name] = udt_name

        # Step 2: Create the CREATE TABLE CQL for the table
        cql = f"CREATE TABLE IF NOT EXISTS {table_name} ("
        
        # Add the partition key columns
        for pk_col in part_key:
            col_name, col_type = parse_column_and_type(pk_col)
            cql += f"{col_name} {col_type}, "
        
        # Add the clustering key columns
        for ck_col in c_key:
            col_name, col_type = parse_column_and_type(ck_col)
            cql += f"{col_name} {col_type}, "

        # Add the non-key columns
        for col in non_key_cols:
            match = re.search(r'set<frozen <\{(.*)\}>>', col)
            if match:
                # Use the corresponding UDT type for the set<frozen<...>> column
                udt_name = col.replace(":", "").split()[0]
                #udt_name = col.split()[0]  # Use the column name as the UDT name
                cql += f"{udt_name} set<frozen<{udt_name}>>, "
            else:
                col_name, col_type = parse_column_and_type(col)
                if col_name:  # Only add non-SET types with valid names
                    cql += f"{col_name} {col_type}, "

        # Add primary key definition
        primary_keys = ", ".join(pk.split(":")[0] for pk in part_key)  # Partition keys
        clustering_keys = ", ".join(ck.split(":")[0] for ck in c_key)  # Clustering keys
        primary_key_clause = f"PRIMARY KEY ({primary_keys}"
        if clustering_keys:
            primary_key_clause += f", {clustering_keys}"
        primary_key_clause += ")"

        cql += primary_key_clause + ");"  # Finalize the table definition
        cql_commands.append(cql)
    
    # Return all the CQL commands as a single string
    return "\n".join(cql_commands)

# ===== cell 20 (code #21) =====
if __name__ == '__main__':
    
    # Mapping TUML classes to SDG vertices
    graph_result = {}
    edges = read_uml_class_data(uml_path)[1]
    for r in edges.keys():
        map_relationship_to_edge(r, edges[r]['lSide'], edges[r]['rSide'])
        map_relationship_to_edge(r, edges[r]['rSide'], edges[r]['lSide'])

    # Mapping vertices to table schemas
    vertex_set = set()
    for item in graph_result:
        if 'tmp' not in graph_result[item]['src']:
            vertex_set.add(graph_result[item]['src'])
        if 'tmp' not in graph_result[item]['dest']:
            vertex_set.add(graph_result[item]['dest'])
    cassandra_tables = {}
    cassandra_ref_tables = {}
    for v in vertex_set:
        map_to_table_fuction(v, cassandra_ref_tables)
    cassandra_tables = copy.deepcopy(cassandra_ref_tables)

    
    # Mapping edges to table schemas
    for relation in graph_result:
        relation_name = relation.split(',')[0]
        if "2" in relation_name:
            relation_name = relation_name.replace("2", "")  # Remove "2"      
        src = graph_result[relation]['src']
        dest = graph_result[relation]['dest']
        if 'Ref' in relation:
            if 'temporal' in edges[relation_name]:
                temporal_referencing_fuction(relation_name, src, dest)
            else:
                non_temporal_referencing_fuction(relation_name, src, dest)
        elif 'Denorm_all' in relation:
            e_all = get_incoming_edges(graph_result[relation]['dest'])
            e_all.remove(relation)
            e_keyAtt = e_all.pop()  # e′ labeled as Denormal Keyattr
            v_k = graph_result[e_keyAtt]['src']
            v_i = graph_result[relation]['src']
            new_table_name = graph_result[e_keyAtt]['dest'][4:]
            if 'temporal' in edges[relation_name]:
                temporal_denormalization_fuction(v_i, v_k, new_table_name)
            else:
                non_temporal_denormalization_fuction(v_i, v_k, new_table_name)
    graph_list = create_graph_list(graph_result)
    draw_graph(graph_list)
    print_tables_schema(cassandra_tables)
    cql_code = create_cql_code(cassandra_tables)
    print("-" * 50)
    print("CQL code for generating tables:")
    print("-" * 50)
    print(cql_code)
    

# ===== cell 21 (code #22) =====


# ===== cell 22 (code #23) =====

