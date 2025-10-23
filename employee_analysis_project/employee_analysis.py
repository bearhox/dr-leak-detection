from shiny import App, ui, render, reactive
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import plotly.express as px
import plotly.graph_objects as go
import sys
import os

def load_and_process_data(filepath='dr_leak_drive_times_20242025.csv'):
    """Load and process the Verizon fleet tracking data"""
    print(f"Starting to load data from {filepath}...")
    try:
        # Use just the filename - it will look in the current directory
        df = pd.read_csv(filepath)
        print(f"✓ Successfully loaded {len(df)} records from {filepath}")
    except FileNotFoundError:
        print(f"ERROR: Could not find file: {filepath}")
        print(f"Current directory: {os.getcwd()}")
        print(f"Files in directory: {os.listdir('.')}")
        raise
    except Exception as e:
        print(f"ERROR loading file: {e}")
        raise
    
    print("✓ Parsing dates...")
    # Convert date and time columns
    df['Start date'] = pd.to_datetime(df['Start date'])
    df['date'] = df['Start date'].dt.date
    df['year'] = df['Start date'].dt.year
    df['month'] = df['Start date'].dt.to_period('M').astype(str)
    df['month_name'] = df['Start date'].dt.strftime('%B')
    df['day_of_week'] = df['Start date'].dt.day_name()
    df['week_number'] = df['Start date'].dt.isocalendar().week
    df['is_weekend'] = df['Start date'].dt.dayofweek >= 5
    
    print("✓ Parsing duration columns...")
    
    # Parse time duration columns (format like "8h 30m")
    def parse_duration(duration_str):
        """Convert duration string like '8h 30m' to hours"""
        if pd.isna(duration_str) or duration_str == '':
            return 0.0
        try:
            hours = 0.0
            minutes = 0.0
            parts = str(duration_str).strip().split()
            for part in parts:
                if 'h' in part:
                    hours = float(part.replace('h', ''))
                elif 'm' in part:
                    minutes = float(part.replace('m', ''))
            return hours + (minutes / 60)
        except:
            return 0.0
    
    print("✓ Applying duration parsing...")
    # Apply duration parsing
    df['total_hours'] = df['Total Hours'].apply(parse_duration)
    df['idle_hours'] = df['Total Idle Duration'].apply(parse_duration)
    df['driving_hours'] = df['Total Driving Duration'].apply(parse_duration)
    df['stop_hours'] = df['Total Stop Duration'].apply(parse_duration)
    df['regular_hours'] = df['Regular Hours'].apply(parse_duration)
    df['overtime_hours'] = df['Overtime Hours'].apply(parse_duration)
    
    print("✓ Calculating distances...")
    # Calculate distance traveled (odometer end - start)
    df['distance_miles'] = df['Odometer End'] - df['Odometer Start']
    df['distance_miles'] = df['distance_miles'].clip(lower=0)  # Remove negative values
    
    # Convert idle duration to minutes for easier reading
    df['idle_minutes'] = df['idle_hours'] * 60
    
    print("✓ Mapping employee names...")
    
    # Clean employee names - map vehicle names to employee names
    df['employee'] = df['Name'].str.strip()
    
    # Create mapping dictionary
    vehicle_to_employee = {
        '2019 Ford Transit': 'Kristofer',
        '2023 FORD TRANSIT': 'Courtney',
        '2023 Ford Transit 250 Cargo': 'Vince',
        '2023 Ford Transit 250XL': 'Steve',
        '2023 Ford Transit Van': 'Jason',
        '2024 FORD TRANSIT': 'AJ',
        '358503108565319_20250818T23:21:54': 'Drew'
    }
    
    # Map vehicle names to employee names
    df['employee'] = df['employee'].map(vehicle_to_employee).fillna(df['employee'])
    
    # Filter out invalid entries
    df = df[df['total_hours'] > 0]
    
    print(f"✓ Processed data: {len(df)} valid records")
    print(f"✓ Employees: {sorted(df['employee'].unique().tolist())}")
    print(f"✓ Date range: {df['date'].min()} to {df['date'].max()}")
    print("✓ Data loading complete!\n")
    
    return df

# Load data
print("\n" + "="*60)
print("LOADING FLEET DATA")
print("="*60)
df = load_and_process_data()
print("="*60)
print("STARTING SHINY APP")
print("="*60 + "\n")

# UI
app_ui = ui.page_fillable(
    ui.panel_title("Dr. Leak Plumbing - Fleet Tracking Dashboard", "Fleet Analytics"),
    
    ui.layout_sidebar(
        ui.sidebar(
            ui.input_select(
                "employee_filter",
                "Select Employee(s):",
                choices=["All Employees"] + sorted(df['employee'].unique().tolist()),
                selected="All Employees",
                multiple=True
            ),
            ui.input_date_range(
                "date_range",
                "Date Range:",
                start=df['date'].min(),
                end=df['date'].max()
            ),
            ui.input_checkbox_group(
                "day_filter",
                "Days of Week:",
                choices=['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'],
                selected=['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
            ),
            ui.input_checkbox(
                "include_weekends",
                "Include Weekend Work",
                value=True
            ),
            ui.hr(),
            ui.markdown(f"**Data Range:** {df['date'].min()} to {df['date'].max()}"),
            ui.markdown(f"**Total Records:** {len(df):,}"),
            ui.markdown(f"**Employees:** {len(df['employee'].unique())}"),
            width=300
        ),
        
        ui.navset_tab(
            ui.nav_panel(
                "Overview",
                ui.layout_columns(
                    ui.value_box(
                        "Average Daily Hours",
                        ui.output_text("avg_hours"),
                        showcase=ui.span("⏰", style="font-size: 3rem;"),
                        theme="bg-gradient-blue"
                    ),
                    ui.value_box(
                        "Total Days Worked",
                        ui.output_text("total_days"),
                        showcase=ui.span("📅", style="font-size: 3rem;"),
                        theme="bg-gradient-indigo"
                    ),
                    ui.value_box(
                        "Weekends Worked",
                        ui.output_text("weekends_worked"),
                        showcase=ui.span("🔧", style="font-size: 3rem;"),
                        theme="bg-gradient-purple"
                    ),
                    ui.value_box(
                        "Avg Daily Distance",
                        ui.output_text("avg_distance"),
                        showcase=ui.span("🚗", style="font-size: 3rem;"),
                        theme="bg-gradient-teal"
                    ),
                    col_widths=[3, 3, 3, 3]
                ),
                ui.layout_columns(
                    ui.card(
                        ui.card_header("Hours by Day of Week"),
                        ui.output_ui("dow_plot")
                    ),
                    ui.card(
                        ui.card_header("Monthly Work Hours Trend"),
                        ui.output_ui("monthly_trend")
                    ),
                    col_widths=[6, 6]
                ),
                ui.card(
                    ui.card_header("Employee Performance Comparison"),
                    ui.output_ui("employee_comparison")
                )
            ),
            
            ui.nav_panel(
                "Time Analysis",
                ui.layout_columns(
                    ui.card(
                        ui.card_header("Monday vs Friday Analysis"),
                        ui.output_ui("mon_fri_comparison")
                    ),
                    ui.card(
                        ui.card_header("Busiest Months"),
                        ui.output_ui("busiest_months")
                    ),
                    col_widths=[6, 6]
                ),
                ui.card(
                    ui.card_header("Year-over-Year Comparison"),
                    ui.output_ui("yoy_comparison")
                ),
                ui.layout_columns(
                    ui.card(
                        ui.card_header("Longest Work Days"),
                        ui.output_table("longest_days")
                    ),
                    ui.card(
                        ui.card_header("Overtime Analysis"),
                        ui.output_ui("overtime_plot")
                    ),
                    col_widths=[6, 6]
                )
            ),
            
            ui.nav_panel(
                "Efficiency Metrics",
                ui.layout_columns(
                    ui.card(
                        ui.card_header("Time Breakdown"),
                        ui.output_ui("time_breakdown")
                    ),
                    ui.card(
                        ui.card_header("Distance vs Hours"),
                        ui.output_ui("distance_hours_scatter")
                    ),
                    col_widths=[6, 6]
                ),
                ui.layout_columns(
                    ui.card(
                        ui.card_header("Idle Time Analysis by Employee"),
                        ui.output_ui("idle_time_plot")
                    ),
                    ui.card(
                        ui.card_header("Efficiency Metrics Table"),
                        ui.output_table("efficiency_table")
                    ),
                    col_widths=[6, 6]
                ),
                ui.card(
                    ui.card_header("Weekly Performance Heatmap"),
                    ui.output_ui("weekly_heatmap")
                )
            ),
            
            ui.nav_panel(
                "Attendance",
                ui.layout_columns(
                    ui.value_box(
                        "Total Weekdays Off",
                        ui.output_text("total_weekdays_off"),
                        showcase=ui.span("🏖️", style="font-size: 3rem;"),
                        theme="bg-gradient-orange"
                    ),
                    ui.value_box(
                        "Avg Days Off per Employee",
                        ui.output_text("avg_days_off"),
                        showcase=ui.span("📊", style="font-size: 3rem;"),
                        theme="bg-gradient-red"
                    ),
                    col_widths=[6, 6]
                ),
                ui.card(
                    ui.card_header("Weekdays Off by Employee"),
                    ui.output_ui("weekdays_off_chart")
                ),
                ui.card(
                    ui.card_header("Detailed Weekdays Off"),
                    ui.output_table("weekdays_off_table")
                )
            ),
            
            ui.nav_panel(
                "Locations",
                ui.card(
                    ui.card_header("Most Frequent Start Locations"),
                    ui.output_ui("start_locations")
                ),
                ui.card(
                    ui.card_header("Most Frequent End Locations"),
                    ui.output_ui("end_locations")
                )
            ),
            
            ui.nav_panel(
                "Detailed Data",
                ui.download_button("download_data", "Download Filtered Data (CSV)"),
                ui.card(
                    ui.card_header("Raw Data Table"),
                    ui.output_data_frame("data_table")
                )
            )
        )
    )
)

# Server
def server(input, output, session):
    
    @reactive.Calc
    def filtered_data():
        """Filter data based on user inputs"""
        data = df.copy()
        
        # Date range filter
        data = data[
            (data['date'] >= input.date_range()[0]) &
            (data['date'] <= input.date_range()[1])
        ]
        
        # Employee filter
        if "All Employees" not in input.employee_filter():
            data = data[data['employee'].isin(input.employee_filter())]
        
        # Day of week filter
        data = data[data['day_of_week'].isin(input.day_filter())]
        
        # Weekend filter
        if not input.include_weekends():
            data = data[~data['is_weekend']]
        
        return data
    
    # Value boxes
    @output
    @render.text
    def avg_hours():
        data = filtered_data()
        return f"{data['total_hours'].mean():.1f} hrs"
    
    @output
    @render.text
    def total_days():
        return f"{len(filtered_data()):,}"
    
    @output
    @render.text
    def weekends_worked():
        data = filtered_data()
        return f"{data['is_weekend'].sum():,} days"
    
    @output
    @render.text
    def avg_distance():
        data = filtered_data()
        return f"{data['distance_miles'].mean():.1f} mi"
    
    # Overview plots
    @output
    @render.ui
    def dow_plot():
        data = filtered_data()
        dow_order = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
        dow_data = data.groupby('day_of_week')['total_hours'].mean().reindex(dow_order).dropna()
        
        fig = px.bar(
            x=dow_data.index,
            y=dow_data.values,
            labels={'x': 'Day of Week', 'y': 'Average Hours'},
            title='Average Hours by Day of Week',
            text=dow_data.values
        )
        fig.update_traces(marker_color='steelblue', texttemplate='%{text:.1f}h', textposition='outside')
        return ui.HTML(fig.to_html(full_html=False, include_plotlyjs='cdn'))
    
    @output
    @render.ui
    def monthly_trend():
        data = filtered_data()
        monthly = data.groupby('month')['total_hours'].sum().reset_index()
        
        fig = px.line(
            monthly,
            x='month',
            y='total_hours',
            labels={'month': 'Month', 'total_hours': 'Total Hours'},
            title='Total Work Hours by Month',
            markers=True
        )
        fig.update_traces(line_color='steelblue', marker_size=8)
        fig.update_xaxes(tickangle=45)
        return ui.HTML(fig.to_html(full_html=False, include_plotlyjs='cdn'))
    
    @output
    @render.ui
    def employee_comparison():
        data = filtered_data()
        emp_stats = data.groupby('employee').agg({
            'total_hours': 'mean',
            'date': 'count'
        }).round(1).reset_index()
        emp_stats.columns = ['employee', 'avg_hours', 'days_worked']
        emp_stats = emp_stats.sort_values('avg_hours', ascending=True)
        
        fig = px.bar(
            emp_stats,
            y='employee',
            x='avg_hours',
            orientation='h',
            labels={'employee': 'Employee', 'avg_hours': 'Avg Daily Hours'},
            title='Average Daily Hours by Employee',
            text='avg_hours',
            hover_data=['days_worked']
        )
        fig.update_traces(texttemplate='%{text:.1f}h', textposition='outside', marker_color='steelblue')
        return ui.HTML(fig.to_html(full_html=False, include_plotlyjs='cdn'))
    
    # Time analysis plots
    @output
    @render.ui
    def mon_fri_comparison():
        data = filtered_data()
        mon_fri = data[data['day_of_week'].isin(['Monday', 'Friday'])]
        
        if len(mon_fri) == 0:
            fig = go.Figure()
            fig.add_annotation(text="No Monday or Friday data in selection", 
                             xref="paper", yref="paper", x=0.5, y=0.5, showarrow=False)
            return ui.HTML(fig.to_html(full_html=False, include_plotlyjs='cdn'))
        
        fig = px.box(
            mon_fri,
            x='day_of_week',
            y='total_hours',
            labels={'day_of_week': 'Day', 'total_hours': 'Work Hours'},
            title='Monday vs Friday Work Hours Distribution',
            color='day_of_week',
            color_discrete_map={'Monday': '#1f77b4', 'Friday': '#ff7f0e'}
        )
        
        # Add mean values as annotations
        for day in ['Monday', 'Friday']:
            day_data = mon_fri[mon_fri['day_of_week'] == day]
            if len(day_data) > 0:
                mean_val = day_data['total_hours'].mean()
                fig.add_annotation(
                    x=day, y=mean_val,
                    text=f"Avg: {mean_val:.1f}h",
                    showarrow=False,
                    yshift=10
                )
        
        return ui.HTML(fig.to_html(full_html=False, include_plotlyjs='cdn'))
    
    @output
    @render.ui
    def busiest_months():
        data = filtered_data()
        monthly = data.groupby('month').agg({
            'total_hours': 'sum',
            'date': 'count'
        }).reset_index()
        monthly.columns = ['month', 'total_hours', 'days_worked']
        monthly = monthly.sort_values('total_hours', ascending=False).head(12)
        
        fig = px.bar(
            monthly,
            x='month',
            y='total_hours',
            labels={'month': 'Month', 'total_hours': 'Total Hours'},
            title='Top 12 Busiest Months',
            text='total_hours',
            hover_data=['days_worked']
        )
        fig.update_traces(texttemplate='%{text:.0f}h', textposition='outside', marker_color='steelblue')
        fig.update_xaxes(tickangle=45)
        return ui.HTML(fig.to_html(full_html=False, include_plotlyjs='cdn'))
    
    @output
    @render.ui
    def yoy_comparison():
        data = filtered_data()
        if len(data['year'].unique()) < 2:
            fig = go.Figure()
            fig.add_annotation(
                text="Need data from multiple years for comparison",
                xref="paper", yref="paper",
                x=0.5, y=0.5, showarrow=False
            )
            return ui.HTML(fig.to_html(full_html=False, include_plotlyjs='cdn'))
        
        # Create month ordering
        month_order = ['January', 'February', 'March', 'April', 'May', 'June',
                      'July', 'August', 'September', 'October', 'November', 'December']
        
        yoy = data.groupby(['year', 'month_name'])['total_hours'].sum().reset_index()
        yoy['month_name'] = pd.Categorical(yoy['month_name'], categories=month_order, ordered=True)
        yoy = yoy.sort_values('month_name')
        
        fig = px.line(
            yoy,
            x='month_name',
            y='total_hours',
            color='year',
            labels={'month_name': 'Month', 'total_hours': 'Total Hours', 'year': 'Year'},
            title='Year-over-Year Monthly Comparison',
            markers=True
        )
        fig.update_xaxes(tickangle=45)
        return ui.HTML(fig.to_html(full_html=False, include_plotlyjs='cdn'))
    
    @output
    @render.table
    def longest_days():
        data = filtered_data()
        longest = data.nlargest(10, 'total_hours')[
            ['date', 'employee', 'total_hours', 'overtime_hours', 'distance_miles']
        ].copy()
        longest['total_hours'] = longest['total_hours'].round(2)
        longest['overtime_hours'] = longest['overtime_hours'].round(2)
        longest['distance_miles'] = longest['distance_miles'].round(1)
        longest.columns = ['Date', 'Employee', 'Total Hours', 'OT Hours', 'Distance (mi)']
        return longest
    
    @output
    @render.ui
    def overtime_plot():
        data = filtered_data()
        ot_data = data[data['overtime_hours'] > 0]
        
        if len(ot_data) == 0:
            fig = go.Figure()
            fig.add_annotation(text="No overtime recorded in selection", 
                             xref="paper", yref="paper", x=0.5, y=0.5, showarrow=False)
            return ui.HTML(fig.to_html(full_html=False, include_plotlyjs='cdn'))
        
        ot_summary = ot_data.groupby('employee')['overtime_hours'].sum().sort_values(ascending=True).reset_index()
        
        fig = px.bar(
            ot_summary,
            y='employee',
            x='overtime_hours',
            orientation='h',
            labels={'overtime_hours': 'Total Overtime Hours', 'employee': 'Employee'},
            title='Total Overtime Hours by Employee',
            text='overtime_hours'
        )
        fig.update_traces(texttemplate='%{text:.1f}h', textposition='outside', marker_color='orange')
        return ui.HTML(fig.to_html(full_html=False, include_plotlyjs='cdn'))
    
    # Efficiency plots
    @output
    @render.ui
    def time_breakdown():
        data = filtered_data()
        avg_breakdown = {
            'Driving': data['driving_hours'].mean(),
            'Idle': data['idle_hours'].mean(),
            'Stopped': data['stop_hours'].mean()
        }
        
        fig = px.pie(
            values=list(avg_breakdown.values()),
            names=list(avg_breakdown.keys()),
            title='Average Daily Time Breakdown',
            hole=0.4
        )
        fig.update_traces(textposition='inside', textinfo='label+percent+value')
        return ui.HTML(fig.to_html(full_html=False, include_plotlyjs='cdn'))
    
    @output
    @render.ui
    def distance_hours_scatter():
        data = filtered_data()
        
        fig = px.scatter(
            data,
            x='total_hours',
            y='distance_miles',
            color='employee',
            labels={'total_hours': 'Work Hours', 'distance_miles': 'Distance (miles)'},
            title='Work Hours vs Distance Traveled',
            trendline='ols',
            hover_data=['date']
        )
        return ui.HTML(fig.to_html(full_html=False, include_plotlyjs='cdn'))
    
    @output
    @render.ui
    def idle_time_plot():
        data = filtered_data()
        emp_idle = data.groupby('employee')['idle_minutes'].mean().sort_values(ascending=True).reset_index()
        
        fig = px.bar(
            emp_idle,
            x='idle_minutes',
            y='employee',
            orientation='h',
            labels={'idle_minutes': 'Average Idle Time (minutes)', 'employee': 'Employee'},
            title='Average Daily Idle Time by Employee',
            text='idle_minutes'
        )
        fig.update_traces(texttemplate='%{text:.0f} min', textposition='outside', marker_color='coral')
        return ui.HTML(fig.to_html(full_html=False, include_plotlyjs='cdn'))
    
    @output
    @render.table
    def efficiency_table():
        data = filtered_data()
        efficiency = data.groupby('employee').agg({
            'total_hours': 'mean',
            'driving_hours': 'mean',
            'idle_hours': 'mean',
            'distance_miles': 'mean'
        }).round(2)
        
        efficiency['miles_per_hour'] = (efficiency['distance_miles'] / efficiency['total_hours']).round(1)
        efficiency['idle_percent'] = ((efficiency['idle_hours'] / efficiency['total_hours']) * 100).round(1)
        
        efficiency = efficiency.reset_index()
        efficiency.columns = ['Employee', 'Avg Hours', 'Driving Hrs', 'Idle Hrs', 'Avg Miles', 'Mi/Hr', 'Idle %']
        return efficiency
    
    @output
    @render.ui
    def weekly_heatmap():
        data = filtered_data()
        data['week_year'] = data['year'].astype(str) + '-W' + data['week_number'].astype(str).str.zfill(2)
        
        heatmap_data = data.groupby(['week_year', 'day_of_week'])['total_hours'].mean().reset_index()
        heatmap_pivot = heatmap_data.pivot(index='week_year', columns='day_of_week', values='total_hours')
        
        dow_order = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
        heatmap_pivot = heatmap_pivot.reindex(columns=dow_order)
        
        # Limit to last 26 weeks for readability
        heatmap_pivot = heatmap_pivot.tail(26)
        
        fig = px.imshow(
            heatmap_pivot,
            labels={'x': 'Day of Week', 'y': 'Week', 'color': 'Avg Hours'},
            title='Weekly Performance Heatmap (Last 26 Weeks)',
            aspect='auto',
            color_continuous_scale='Blues'
        )
        fig.update_xaxes(side='top')
        return ui.HTML(fig.to_html(full_html=False, include_plotlyjs='cdn'))
    
    # Location analysis
    @output
    @render.ui
    def start_locations():
        data = filtered_data()
        start_loc = data['Start Location'].value_counts().head(15).reset_index()
        start_loc.columns = ['Location', 'Count']
        
        fig = px.bar(
            start_loc,
            y='Location',
            x='Count',
            orientation='h',
            labels={'Location': 'Start Location', 'Count': 'Number of Trips'},
            title='Top 15 Start Locations',
            text='Count'
        )
        fig.update_traces(textposition='outside', marker_color='steelblue')
        return ui.HTML(fig.to_html(full_html=False, include_plotlyjs='cdn'))
    
    @output
    @render.ui
    def end_locations():
        data = filtered_data()
        end_loc = data['End Location'].value_counts().head(15).reset_index()
        end_loc.columns = ['Location', 'Count']
        
        fig = px.bar(
            end_loc,
            y='Location',
            x='Count',
            orientation='h',
            labels={'Location': 'End Location', 'Count': 'Number of Trips'},
            title='Top 15 End Locations',
            text='Count'
        )
        fig.update_traces(textposition='outside', marker_color='teal')
        return ui.HTML(fig.to_html(full_html=False, include_plotlyjs='cdn'))
    
    # Attendance/Days Off Analysis
    @output
    @render.text
    def total_weekdays_off():
        # Get all weekdays in the date range
        start_date = input.date_range()[0]
        end_date = input.date_range()[1]
        all_dates = pd.date_range(start=start_date, end=end_date, freq='D')
        weekdays = all_dates[all_dates.dayofweek < 5]  # Monday=0 to Friday=4
        
        # Get the employees in the filtered data
        data = filtered_data()
        employees = df['employee'].unique()
        
        # Count expected workdays vs actual workdays
        total_expected = len(weekdays) * len(employees)
        total_actual = len(data[~data['is_weekend']])
        total_off = total_expected - total_actual
        
        return f"{total_off:,} days"
    
    @output
    @render.text
    def avg_days_off():
        # Get all weekdays in the date range
        start_date = input.date_range()[0]
        end_date = input.date_range()[1]
        all_dates = pd.date_range(start=start_date, end=end_date, freq='D')
        weekdays = all_dates[all_dates.dayofweek < 5]
        
        data = filtered_data()
        employees = df['employee'].unique()
        
        # Calculate per employee
        total_expected = len(weekdays) * len(employees)
        total_actual = len(data[~data['is_weekend']])
        total_off = total_expected - total_actual
        avg_off = total_off / len(employees) if len(employees) > 0 else 0
        
        return f"{avg_off:.1f} days"
    
    @output
    @render.ui
    def weekdays_off_chart():
        # Get all weekdays in the date range
        start_date = input.date_range()[0]
        end_date = input.date_range()[1]
        all_dates = pd.date_range(start=start_date, end=end_date, freq='D')
        weekdays = pd.DataFrame({'date': all_dates[all_dates.dayofweek < 5].date})
        
        # Get actual work data (weekdays only)
        data = filtered_data()
        work_data = data[~data['is_weekend']]
        
        # Calculate days off per employee
        employees = df['employee'].unique()
        days_off_list = []
        
        for emp in employees:
            emp_data = work_data[work_data['employee'] == emp]
            worked_days = len(emp_data)
            expected_days = len(weekdays)
            days_off = expected_days - worked_days
            days_off_list.append({'employee': emp, 'days_off': days_off})
        
        days_off_df = pd.DataFrame(days_off_list).sort_values('days_off', ascending=True)
        
        fig = px.bar(
            days_off_df,
            y='employee',
            x='days_off',
            orientation='h',
            labels={'days_off': 'Weekdays Off', 'employee': 'Employee'},
            title='Weekdays Off by Employee',
            text='days_off'
        )
        fig.update_traces(textposition='outside', marker_color='orange')
        return ui.HTML(fig.to_html(full_html=False, include_plotlyjs='cdn'))
    
    @output
    @render.table
    def weekdays_off_table():
        # Get all weekdays in the date range
        start_date = input.date_range()[0]
        end_date = input.date_range()[1]
        all_dates = pd.date_range(start=start_date, end=end_date, freq='D')
        weekdays = pd.DataFrame({'date': all_dates[all_dates.dayofweek < 5].date})
        
        # Get actual work data (weekdays only)
        data = filtered_data()
        work_data = data[~data['is_weekend']]
        
        # Calculate detailed stats per employee
        employees = df['employee'].unique()
        details = []
        
        for emp in employees:
            emp_data = work_data[work_data['employee'] == emp]
            worked_days = len(emp_data)
            expected_days = len(weekdays)
            days_off = expected_days - worked_days
            attendance_rate = (worked_days / expected_days * 100) if expected_days > 0 else 0
            
            details.append({
                'Employee': emp,
                'Expected Weekdays': expected_days,
                'Days Worked': worked_days,
                'Days Off': days_off,
                'Attendance %': f"{attendance_rate:.1f}%"
            })
        
        details_df = pd.DataFrame(details).sort_values('Days Off', ascending=False)
        return details_df
    
    # Data table
    @output
    @render.data_frame
    def data_table():
        data = filtered_data()[
            ['date', 'employee', 'Start Time', 'End Time', 'total_hours', 
             'regular_hours', 'overtime_hours', 'distance_miles', 'idle_minutes', 
             'Start Location', 'End Location']
        ].copy()
        data['total_hours'] = data['total_hours'].round(2)
        data['regular_hours'] = data['regular_hours'].round(2)
        data['overtime_hours'] = data['overtime_hours'].round(2)
        data['distance_miles'] = data['distance_miles'].round(1)
        data['idle_minutes'] = data['idle_minutes'].round(0)
        data.columns = ['Date', 'Employee', 'Start Time', 'End Time', 'Total Hrs', 
                        'Regular Hrs', 'OT Hrs', 'Distance (mi)', 'Idle (min)', 
                        'Start Location', 'End Location']
        return render.DataGrid(data, width="100%", height="600px")
    
    @output
    @render.download(filename=f"fleet_data_{datetime.now().strftime('%Y%m%d')}.csv")
    def download_data():
        data = filtered_data()
        yield data.to_csv(index=False)

# Create the app
app = App(app_ui, server)

# This allows running with: python employee_analysis.py
if __name__ == "__main__":
    print("\n" + "="*60)
    print("Dr. Leak Fleet Tracking Dashboard")
    print("="*60)
    print("\nTo run this dashboard, use:")
    print("  shiny run employee_analysis.py")
    print("\nOr run it directly with:")
    print("  python employee_analysis.py")
    print("="*60 + "\n")
