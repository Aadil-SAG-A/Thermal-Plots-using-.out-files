import re
import os
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import configparser

def parse_thermal_output(filepath='case.out'):
    """
    Parses a Thermal Desktop .out file to extract temperature data for each
    submodel at each time step.
    """
    print(f"🚀 Starting to parse file: {filepath}")
    if not os.path.exists(filepath):
        print(f"Error: File not found at '{filepath}'")
        return None

    time_pattern = re.compile(r"^\s*PROBLEM TIME\s+TIMEN\s*=\s*([\d\.]+)")
    submodel_pattern = re.compile(r"^\s*SUBMODEL NAME\s*=\s*(\w+)")
    # Updated regex to handle scientific notation (e.g., 1.23E-04)
    temp_pattern = re.compile(r"T\s+\d+=\s*([\d\.\-E\+e]+)")

    data = {}
    current_time = None
    current_submodel = None

    with open(filepath, 'r') as f:
        for line in f:
            time_match = time_pattern.search(line)
            if time_match:
                current_time = float(time_match.group(1))
                if current_time not in data:
                    data[current_time] = {}
                continue

            submodel_match = submodel_pattern.search(line)
            if submodel_match:
                current_submodel = submodel_match.group(1)
                continue

            if current_time is not None and current_submodel is not None:
                temperatures = temp_pattern.findall(line)
                if temperatures:
                    if current_submodel not in data[current_time]:
                        data[current_time][current_submodel] = []
                    data[current_time][current_submodel].extend([float(t) for t in temperatures])
    
    print("✅ Parsing complete.")
    return data

def get_plot_config():
    """Reads plot settings from config.ini, ensuring it's in the script's directory."""
    config = configparser.ConfigParser()
    # Build path relative to the script's location
    script_dir = os.path.dirname(os.path.abspath(__file__))
    config_path = os.path.join(script_dir, 'config.ini')
    
    if not os.path.exists(config_path):
        raise FileNotFoundError(f"Configuration file '{config_path}' not found. Please create it.")
    
    config.read(config_path)
    return config

def process_and_export_data(parsed_data, script_dir, output_dir='thermal_analysis_output'):
    """
    Processes parsed data, calculates stats, saves to CSV, and generates plots
    based on settings from config.ini.
    """
    if not parsed_data:
        print("No data was parsed. Exiting processing step.")
        return

    print("⚙️ Reading plot configuration from config.ini...")
    try:
        plot_config = get_plot_config()
    except FileNotFoundError as e:
        print(f"Error: {e}")
        return

    # Create output directory relative to the script's location
    full_output_dir = os.path.join(script_dir, output_dir)
    print(f"📊 Calculating statistics (Min, Max, Average)...")
    os.makedirs(full_output_dir, exist_ok=True)

    records = []
    for time, submodels in parsed_data.items():
        for submodel, temps in submodels.items():
            if temps:
                records.append({
                    'Time (s)': time,
                    'Component': submodel,
                    'Min_Temp': min(temps),
                    'Max_Temp': max(temps),
                    'Avg_Temp': sum(temps) / len(temps),
                    'Node_Count': len(temps)
                })

    df = pd.DataFrame(records)
    # Convert time to minutes for plotting
    df['Time (min)'] = df['Time (s)'] / 60.0
    df = df.sort_values(by=['Component', 'Time (min)']).reset_index(drop=True)

    csv_path = os.path.join(full_output_dir, 'summary_statistics.csv')
    df.to_csv(csv_path, index=False)
    print(f"✔️ Summary statistics saved to: {csv_path}")

    # --- Apply Font Settings Globally ---
    plt.rcParams['font.family'] = plot_config.get('FONTS', 'font_family')

    components = df['Component'].unique()
    print(f"📈 Generating plots for {len(components)} components...")

    for component in components:
        component_df = df[df['Component'] == component]
        
        ps = plot_config['PLOT_SETTINGS']
        fig, ax = plt.subplots(figsize=(
            ps.getfloat('figure_width'),
            ps.getfloat('figure_height')
        ))
        
        # --- Apply Line Settings ---
        cs = plot_config['COLORS_AND_STYLES']
        line_thickness = cs.getfloat('line_thickness')
        
        ax.plot(component_df['Time (min)'], component_df['Max_Temp'], linestyle=cs.get('max_line_style'), color=cs.get('max_line_color'), linewidth=line_thickness, label='Max Temperature')
        ax.plot(component_df['Time (min)'], component_df['Avg_Temp'], linestyle=cs.get('avg_line_style'), color=cs.get('avg_line_color'), linewidth=line_thickness, label='Average Temperature')
        ax.plot(component_df['Time (min)'], component_df['Min_Temp'], linestyle=cs.get('min_line_style'), color=cs.get('min_line_color'), linewidth=line_thickness, label='Min Temperature')
        
        # --- Apply Font and Title Settings ---
        fs = plot_config['FONTS']
        
        plot_title = ps.get('plot_title')
        if plot_title.lower() == 'auto':
            # Clean up component name for the title
            clean_component_name = component
            if clean_component_name.upper().startswith('P_'):
                clean_component_name = clean_component_name[2:] # Slice off the 'P_'
            plot_title = clean_component_name.replace('_', ' ').upper()
        
        ax.set_title(plot_title, fontsize=fs.getint('title_fontsize'), fontweight='bold')
        ax.set_xlabel('Time (minutes)', fontsize=fs.getint('label_fontsize'), fontweight='bold')
        ax.set_ylabel('Temperature (°C)', fontsize=fs.getint('label_fontsize'), fontweight='bold')
        
        # --- Apply Axis Limit Settings ---
        x_range_str = ps.get('plot_x_range')
        if x_range_str.lower() != 'auto':
            start, end = map(float, x_range_str.split(','))
            ax.set_xlim(start, end)
        
        y_range_str = ps.get('plot_y_range')
        if y_range_str.lower() != 'auto':
            start, end = map(float, y_range_str.split(','))
            ax.set_ylim(start, end)

        # --- Apply Tick and Grid Settings ---
        at = plot_config['AXIS_TICKS']
        ax.yaxis.set_major_locator(mticker.MultipleLocator(at.getfloat('y_tick_interval')))
        ax.xaxis.set_major_locator(mticker.MultipleLocator(ps.getfloat('time_tick_interval')))
        
        # Apply size and rotation
        ax.tick_params(axis='x', which='major', labelsize=fs.getint('axis_fontsize'), rotation=90)
        ax.tick_params(axis='y', which='major', labelsize=fs.getint('axis_fontsize'))

        # Set tick labels to bold
        for label in ax.get_xticklabels() + ax.get_yticklabels():
            label.set_fontweight('bold')

        # Set grid to light, dashed lines
        ax.grid(True, which='both', color='lightgray', linestyle='--', linewidth=0.75)

        # --- Set thick, black plot boundaries (spines) ---
        for spine in ax.spines.values():
            spine.set_linewidth(2)
            spine.set_edgecolor('black')

        # --- Apply Legend Settings ---
        # Position legend horizontally at the top center, just inside the plot boundary
        legend = ax.legend(loc='upper center', bbox_to_anchor=(0.5, 0.99), ncol=3, 
                           fontsize=fs.getint('legend_fontsize'), frameon=True, framealpha=1.0)
        frame = legend.get_frame()
        frame.set_edgecolor(cs.get('legend_frame_color'))
        frame.set_facecolor(cs.get('legend_background_color'))
        frame.set_linewidth(1.5) # Make the box border more prominent
        
        plot_path = os.path.join(full_output_dir, f'plot_{component}.png')
        plt.savefig(plot_path, dpi=300, bbox_inches='tight')
        plt.close(fig)
        print(f"✔️ Plot saved for {component}: {plot_path}")

# --- Main execution block ---
if __name__ == "__main__":
    # Get the absolute path to the directory where the script is located
    script_directory = os.path.dirname(os.path.abspath(__file__))
    
    # Remember to change this to your actual file name
    input_filename = 'case1.OUT'
    # Construct the full, absolute path to the input file
    full_filepath = os.path.join(script_directory, input_filename)
    
    all_data = parse_thermal_output(full_filepath)
    
    if all_data:
        process_and_export_data(all_data, script_directory)
        print("\n🎉 All done! Check the 'thermal_analysis_output' folder.")
