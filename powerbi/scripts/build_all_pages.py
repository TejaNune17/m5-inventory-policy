# Generated the initial M5.Report layout. The report has since been edited in Power BI Desktop
# and by hand (see powerbi/README.md); re-running this overwrites those changes.
import json
import os
import uuid

report_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "M5.Report")
pages_dir = os.path.join(report_dir, "definition", "pages")

def create_page(page_id, display_name):
    p_dir = os.path.join(pages_dir, page_id)
    os.makedirs(os.path.join(p_dir, "visuals"), exist_ok=True)
    p_meta = {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json",
        "name": page_id,
        "displayName": display_name,
        "displayOption": "FitToPage",
        "height": 1080,
        "width": 1920,
        "objects": {
            "background": [
                {
                    "properties": {
                        "color": {"solid": {"color": {"expr": {"Literal": {"Value": "'#F8FAFC'"}}}}},
                        "transparency": {"expr": {"Literal": {"Value": "0D"}}}
                    }
                }
            ]
        }
    }
    with open(os.path.join(p_dir, "page.json"), "w", encoding="utf-8") as f:
        json.dump(p_meta, f, indent=2)

def save_visual(page_id, vdata):
    vname = vdata["name"]
    v_dir = os.path.join(pages_dir, page_id, "visuals", vname)
    os.makedirs(v_dir, exist_ok=True)
    with open(os.path.join(v_dir, "visual.json"), "w", encoding="utf-8") as f:
        json.dump(vdata, f, indent=2)

def base_container(x, y, w, h, z, title=None):
    vc_objs = {
        "background": [
            {
                "properties": {
                    "show": {"expr": {"Literal": {"Value": "true"}}},
                    "color": {"solid": {"color": {"expr": {"Literal": {"Value": "'#FFFFFF'"}}}}},
                    "transparency": {"expr": {"Literal": {"Value": "0D"}}}
                }
            }
        ],
        "border": [
            {
                "properties": {
                    "show": {"expr": {"Literal": {"Value": "true"}}},
                    "color": {"solid": {"color": {"expr": {"Literal": {"Value": "'#E2E8F0'"}}}}},
                    "width": {"expr": {"Literal": {"Value": "1D"}}},
                    "radius": {"expr": {"Literal": {"Value": "10D"}}}
                }
            }
        ],
        "dropShadow": [
            {
                "properties": {
                    "show": {"expr": {"Literal": {"Value": "true"}}},
                    "color": {"solid": {"color": {"expr": {"Literal": {"Value": "'#0F172A'"}}}}},
                    "transparency": {"expr": {"Literal": {"Value": "95D"}}},
                    "position": {"expr": {"Literal": {"Value": "'Outer'"}}},
                    "preset": {"expr": {"Literal": {"Value": "'BottomRight'"}}}
                }
            }
        ]
    }
    if title:
        vc_objs["title"] = [
            {
                "properties": {
                    "show": {"expr": {"Literal": {"Value": "true"}}},
                    "text": {"expr": {"Literal": {"Value": f"'{title}'"}}},
                    "fontFamily": {"expr": {"Literal": {"Value": "'Segoe UI Semibold'"}}},
                    "fontSize": {"expr": {"Literal": {"Value": "13D"}}},
                    "fontColor": {"solid": {"color": {"expr": {"Literal": {"Value": "'#0F172A'"}}}}},
                    "titleWrap": {"expr": {"Literal": {"Value": "true"}}}
                }
            }
        ]
    return {
        "x": float(x),
        "y": float(y),
        "width": float(w),
        "height": float(h),
        "z": int(z),
        "tabOrder": int(z)
    }, vc_objs

def make_card(name, x, y, w, h, z, entity, prop, is_measure=True, accent_color="#2563EB", val_color="#0F172A", custom_label=None):
    pos, vc_objs = base_container(x, y, w, h, z)
    field_type = "Measure" if is_measure else "Column"
    
    label_text = custom_label if custom_label else prop
    
    return {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.14.0/schema.json",
        "name": name,
        "position": pos,
        "visual": {
            "visualType": "cardVisual",
            "query": {
                "queryState": {
                    "Data": {
                        "projections": [
                            {
                                "field": {
                                    field_type: {
                                        "Expression": {"SourceRef": {"Entity": entity}},
                                        "Property": prop
                                    }
                                },
                                "queryRef": f"{entity}.{prop}",
                                "nativeQueryRef": prop
                            }
                        ]
                    }
                }
            },
            "objects": {
                "accentBar": [
                    {
                        "properties": {
                            "show": {"expr": {"Literal": {"Value": "true"}}},
                            "color": {"solid": {"color": {"expr": {"Literal": {"Value": f"'{accent_color}'"}}}}},
                            "width": {"expr": {"Literal": {"Value": "5D"}}},
                            "position": {"expr": {"Literal": {"Value": "'Left'"}}}
                        },
                        "selector": {"id": "default"}
                    }
                ],
                "value": [
                    {
                        "properties": {
                            "fontFamily": {"expr": {"Literal": {"Value": "'Segoe UI Semibold'"}}},
                            "fontSize": {"expr": {"Literal": {"Value": "22D"}}},
                            "fontColor": {"solid": {"color": {"expr": {"Literal": {"Value": f"'{val_color}'"}}}}},
                            "horizontalAlignment": {"expr": {"Literal": {"Value": "'center'"}}},
                            "textWrap": {"expr": {"Literal": {"Value": "true"}}}
                        },
                        "selector": {"id": "default"}
                    }
                ],
                "label": [
                    {
                        "properties": {
                            "fontFamily": {"expr": {"Literal": {"Value": "'Segoe UI'"}}},
                            "fontSize": {"expr": {"Literal": {"Value": "10D"}}},
                            "fontColor": {"solid": {"color": {"expr": {"Literal": {"Value": "'#64748B'"}}}}}
                        },
                        "selector": {"id": "default"}
                    }
                ],
                "padding": [
                    {
                        "properties": {
                            "paddingSelection": {"expr": {"Literal": {"Value": "'Normal'"}}}
                        },
                        "selector": {"id": "default"}
                    }
                ]
            },
            "visualContainerObjects": vc_objs,
            "drillFilterOtherVisuals": True
        }
    }

def make_slicer(name, x, y, w, h, z, entity, prop, title=None):
    pos, vc_objs = base_container(x, y, w, h, z, title=title)
    return {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.14.0/schema.json",
        "name": name,
        "position": pos,
        "visual": {
            "visualType": "slicer",
            "query": {
                "queryState": {
                    "Values": {
                        "projections": [
                            {
                                "field": {
                                    "Column": {
                                        "Expression": {"SourceRef": {"Entity": entity}},
                                        "Property": prop
                                    }
                                },
                                "queryRef": f"{entity}.{prop}",
                                "nativeQueryRef": prop
                            }
                        ]
                    }
                }
            },
            "visualContainerObjects": vc_objs
        }
    }

def make_table(name, x, y, w, h, z, cols, title=None):
    pos, vc_objs = base_container(x, y, w, h, z, title=title)
    projections = []
    for ent, prop, is_m in cols:
        ftype = "Measure" if is_m else "Column"
        projections.append({
            "field": {
                ftype: {
                    "Expression": {"SourceRef": {"Entity": ent}},
                    "Property": prop
                }
            },
            "queryRef": f"{ent}.{prop}",
            "nativeQueryRef": prop
        })
    return {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.14.0/schema.json",
        "name": name,
        "position": pos,
        "visual": {
            "visualType": "tableEx",
            "query": {
                "queryState": {
                    "Values": {
                        "projections": projections
                    }
                }
            },
            "visualContainerObjects": vc_objs
        }
    }

def make_clustered_bar(name, x, y, w, h, z, cat_ent, cat_prop, y_measures, title):
    pos, vc_objs = base_container(x, y, w, h, z, title=title)
    y_proj = []
    for ent, prop, is_m in y_measures:
        ftype = "Measure" if is_m else "Column"
        y_proj.append({
            "field": {
                ftype: {
                    "Expression": {"SourceRef": {"Entity": ent}},
                    "Property": prop
                }
            },
            "queryRef": f"{ent}.{prop}",
            "nativeQueryRef": prop
        })
    return {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.14.0/schema.json",
        "name": name,
        "position": pos,
        "visual": {
            "visualType": "clusteredBarChart",
            "query": {
                "queryState": {
                    "Category": {
                        "projections": [
                            {
                                "field": {
                                    "Column": {
                                        "Expression": {"SourceRef": {"Entity": cat_ent}},
                                        "Property": cat_prop
                                    }
                                },
                                "queryRef": f"{cat_ent}.{cat_prop}",
                                "nativeQueryRef": cat_prop
                            }
                        ]
                    },
                    "Y": {
                        "projections": y_proj
                    }
                }
            },
            "visualContainerObjects": vc_objs
        }
    }

def make_clustered_col(name, x, y, w, h, z, cat_ent, cat_prop, y_measures, legend_prop=None, title=None):
    pos, vc_objs = base_container(x, y, w, h, z, title=title)
    y_proj = []
    for ent, prop, is_m in y_measures:
        ftype = "Measure" if is_m else "Column"
        y_proj.append({
            "field": {
                ftype: {
                    "Expression": {"SourceRef": {"Entity": ent}},
                    "Property": prop
                }
            },
            "queryRef": f"{ent}.{prop}",
            "nativeQueryRef": prop
        })
    qs = {
        "Category": {
            "projections": [
                {
                    "field": {
                        "Column": {
                            "Expression": {"SourceRef": {"Entity": cat_ent}},
                            "Property": cat_prop
                        }
                    },
                    "queryRef": f"{cat_ent}.{cat_prop}",
                    "nativeQueryRef": cat_prop
                }
            ]
        },
        "Y": {
            "projections": y_proj
        }
    }
    if legend_prop:
        qs["Series"] = {
            "projections": [
                {
                    "field": {
                        "Column": {
                            "Expression": {"SourceRef": {"Entity": cat_ent}},
                            "Property": legend_prop
                        }
                    },
                    "queryRef": f"{cat_ent}.{legend_prop}",
                    "nativeQueryRef": legend_prop
                }
            ]
        }
    return {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.14.0/schema.json",
        "name": name,
        "position": pos,
        "visual": {
            "visualType": "columnChart",
            "query": {
                "queryState": qs
            },
            "visualContainerObjects": vc_objs
        }
    }

def make_line_chart(name, x, y, w, h, z, cat_ent, cat_prop, y_measures, legend_prop=None, title=None):
    pos, vc_objs = base_container(x, y, w, h, z, title=title)
    y_proj = []
    for ent, prop, is_m in y_measures:
        ftype = "Measure" if is_m else "Column"
        y_proj.append({
            "field": {
                ftype: {
                    "Expression": {"SourceRef": {"Entity": ent}},
                    "Property": prop
                }
            },
            "queryRef": f"{ent}.{prop}",
            "nativeQueryRef": prop
        })
    qs = {
        "Category": {
            "projections": [
                {
                    "field": {
                        "Column": {
                            "Expression": {"SourceRef": {"Entity": cat_ent}},
                            "Property": cat_prop
                        }
                    },
                    "queryRef": f"{cat_ent}.{cat_prop}",
                    "nativeQueryRef": cat_prop
                }
            ]
        },
        "Y": {
            "projections": y_proj
        }
    }
    if legend_prop:
        qs["Series"] = {
            "projections": [
                {
                    "field": {
                        "Column": {
                            "Expression": {"SourceRef": {"Entity": cat_ent}},
                            "Property": legend_prop
                        }
                    },
                    "queryRef": f"{cat_ent}.{legend_prop}",
                    "nativeQueryRef": legend_prop
                }
            ]
        }
    return {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.14.0/schema.json",
        "name": name,
        "position": pos,
        "visual": {
            "visualType": "lineChart",
            "query": {
                "queryState": qs
            },
            "visualContainerObjects": vc_objs
        }
    }

# =========================================================================
# BUILD THE 4 PAGES
# =========================================================================

# --- PAGE 1: Executive Summary ---
create_page("page_executive", "Executive Summary")
# Slicers in top bar
s1 = make_slicer("v_exec_slicer_ss", 1250, 20, 310, 80, 100, "mart_kpi", "ss_method", title="Safety Stock Method")
s2 = make_slicer("v_exec_slicer_policy", 1580, 20, 310, 80, 200, "mart_kpi", "policy", title="Filter Policy")
save_visual("page_executive", s1)
save_visual("page_executive", s2)

# KPI Cards
c1 = make_card("v_exec_kpi_total_cost", 30, 115, 360, 105, 300, "_Measures", "Total Cost", is_measure=True, accent_color="#2563EB", val_color="#0F172A", custom_label="Total Inventory Cost")
c2 = make_card("v_exec_kpi_delta_static", 410, 115, 360, 105, 400, "_Measures", "Cost Delta vs Static %", is_measure=True, accent_color="#10B981", val_color="#047857", custom_label="Savings vs Static ROP %")
c3 = make_card("v_exec_kpi_delta_naive", 790, 115, 360, 105, 500, "_Measures", "Cost Delta vs Naive %", is_measure=True, accent_color="#6366F1", val_color="#0F172A", custom_label="Savings vs Naive %")
c4 = make_card("v_exec_kpi_fill_rate", 1170, 115, 345, 105, 600, "_Measures", "Fill Rate", is_measure=True, accent_color="#0EA5E9", val_color="#0F172A", custom_label="Fill Rate (%)")
c5 = make_card("v_exec_kpi_csl", 1535, 115, 355, 105, 700, "_Measures", "Cycle Service Level", is_measure=True, accent_color="#F59E0B", val_color="#0F172A", custom_label="Cycle Service Level (%)")

for c in [c1, c2, c3, c4, c5]: save_visual("page_executive", c)

# Main Cost Breakdown Chart
bar1 = make_clustered_bar("v_exec_cost_breakdown", 30, 235, 1000, 480, 800, "mart_kpi", "policy", [
    ("mart_kpi", "holding_cost", False),
    ("mart_kpi", "order_cost", False),
    ("mart_kpi", "lost_margin", False)
], title="Policy Cost Breakdown: Forecast Policy Costs 4.1% Less Than Static ROP")
save_visual("page_executive", bar1)

# Reference Table
tbl1 = make_table("v_exec_kpi_table", 1050, 235, 840, 480, 900, [
    ("mart_kpi", "policy", False),
    ("mart_kpi", "total_cost", False),
    ("mart_kpi", "fill_rate", False),
    ("mart_kpi", "cycle_service_level", False),
    ("mart_kpi", "holding_cost", False),
    ("mart_kpi", "order_cost", False),
    ("mart_kpi", "lost_margin", False)
], title="Policy Benchmark Matrix (Headline KPIs)")
save_visual("page_executive", tbl1)

# Lower Visuals (Holdings vs Stockout Days)
tbl_ref = make_table("v_exec_lower_metrics", 30, 730, 1860, 310, 1000, [
    ("mart_kpi", "ss_method", False),
    ("mart_kpi", "policy", False),
    ("mart_kpi", "units_demanded", False),
    ("mart_kpi", "units_sold", False),
    ("mart_kpi", "units_lost", False),
    ("mart_kpi", "stockout_days", False),
    ("mart_kpi", "n_orders", False),
    ("mart_kpi", "avg_inventory_value", False),
    ("mart_kpi", "cost_per_unit_sold", False)
], title="Executive Inventory & Order Operations Reference Table")
save_visual("page_executive", tbl_ref)


# --- PAGE 2: Segmentation (ABC-XYZ) ---
create_page("page_segmentation", "Segmentation (ABC-XYZ)")
s_abc = make_slicer("v_seg_slicer_abc", 30, 20, 280, 80, 100, "mart_abc_xyz", "abc", title="Filter ABC Class")
s_xyz = make_slicer("v_seg_slicer_xyz", 330, 20, 280, 80, 200, "mart_abc_xyz", "xyz", title="Filter XYZ Class")
save_visual("page_segmentation", s_abc)
save_visual("page_segmentation", s_xyz)

tbl_abc = make_table("v_seg_matrix_all", 30, 115, 1100, 925, 300, [
    ("mart_abc_xyz", "cell", False),
    ("mart_abc_xyz", "abc", False),
    ("mart_abc_xyz", "xyz", False),
    ("mart_abc_xyz", "series", False),
    ("mart_abc_xyz", "series_share", False),
    ("mart_abc_xyz", "revenue", False),
    ("mart_abc_xyz", "revenue_share", False),
    ("mart_abc_xyz", "sample_series", False),
    ("mart_abc_xyz", "target_service_level", False)
], title="ABC-XYZ Segmentation Grid: SKU Count, Revenue Share & Target Service Level")
save_visual("page_segmentation", tbl_abc)

col_abc_rev = make_clustered_col("v_seg_col_revenue", 1150, 115, 740, 450, 400, "mart_abc_xyz", "cell", [
    ("mart_abc_xyz", "revenue", False)
], title="Revenue by ABC-XYZ Cell (A-Items Account for 80% Total Revenue)")
save_visual("page_segmentation", col_abc_rev)

col_abc_series = make_clustered_col("v_seg_col_series", 1150, 580, 740, 460, 500, "mart_abc_xyz", "cell", [
    ("mart_abc_xyz", "series", False)
], title="SKU Series Count by Cell (C-Z Intermittent Tail Dominates Volume)")
save_visual("page_segmentation", col_abc_series)


# --- PAGE 3: Forecast Accuracy ---
create_page("page_forecast", "Forecast Accuracy")
s_f_model = make_slicer("v_f_slicer_model", 30, 20, 320, 80, 100, "mart_forecast_accuracy", "model", title="Forecast Model")
s_f_cat = make_slicer("v_f_slicer_cat", 370, 20, 320, 80, 200, "mart_forecast_accuracy", "cat_id", title="Category")
s_f_xyz = make_slicer("v_f_slicer_xyz", 710, 20, 320, 80, 300, "mart_forecast_accuracy", "xyz", title="Demand Class (XYZ)")
save_visual("page_forecast", s_f_model)
save_visual("page_forecast", s_f_cat)
save_visual("page_forecast", s_f_xyz)

col_wape = make_clustered_col("v_f_wape_model", 30, 115, 900, 460, 400, "mart_forecast_accuracy", "model", [
    ("_Measures", "WAPE", True)
], title="Model Error (WAPE): ETS (0.749) and MA28 (0.751) Outperform Naive (0.993)")
save_visual("page_forecast", col_wape)

col_wape_xyz = make_clustered_col("v_f_wape_xyz", 950, 115, 940, 460, 500, "mart_forecast_accuracy", "xyz", [
    ("_Measures", "WAPE", True)
], legend_prop="model", title="WAPE by Demand Volatility Class (XYZ): High Volatility (Z) Drives Error")
save_visual("page_forecast", col_wape_xyz)

tbl_models = make_table("v_f_table_models", 30, 595, 1860, 445, 600, [
    ("mart_forecast_accuracy", "model", False),
    ("_Measures", "WAPE", True),
    ("_Measures", "Bias", True),
    ("_Measures", "MASE", True),
    ("_Measures", "RMSSE", True),
    ("_Measures", "RMSSE Revenue Weighted", True)
], title="Comprehensive Model Benchmark Matrix across Rolling Origin Folds")
save_visual("page_forecast", tbl_models)


# --- PAGE 4: Policy Simulation & Sensitivity ---
create_page("page_simulation", "Policy Simulation & Sensitivity")
s_sim_ss = make_slicer("v_sim_slicer_ss", 30, 20, 340, 80, 100, "mart_service_cost_curve", "ss_method", title="Safety Stock Method")
s_sim_oc = make_slicer("v_sim_slicer_oc", 390, 20, 340, 80, 200, "mart_service_cost_curve", "order_cost_per_order", title="Order Cost ($/order)")
save_visual("page_simulation", s_sim_ss)
save_visual("page_simulation", s_sim_oc)

line_frontier = make_line_chart("v_sim_efficient_frontier", 30, 115, 900, 460, 300, "mart_service_cost_curve", "cycle_service_level", [
    ("mart_service_cost_curve", "total_cost", False)
], legend_prop="policy", title="Efficient Frontier: Target Service Level vs Total Cost Trade-Off")
save_visual("page_simulation", line_frontier)

col_oc_sens = make_clustered_col("v_sim_oc_sens", 950, 115, 940, 460, 400, "mart_order_cost_sensitivity", "order_cost_per_order", [
    ("mart_order_cost_sensitivity", "total_cost", False)
], legend_prop="policy", title="Order Cost Sensitivity: Forecast Policy Retains Cost Advantage across $1-$20/Order")
save_visual("page_simulation", col_oc_sens)

tbl_sim_summary = make_table("v_sim_table_summary", 30, 595, 1860, 445, 500, [
    ("mart_service_cost_curve", "policy", False),
    ("mart_service_cost_curve", "target_service_level", False),
    ("mart_service_cost_curve", "cycle_service_level", False),
    ("mart_service_cost_curve", "fill_rate", False),
    ("mart_service_cost_curve", "total_cost", False),
    ("mart_service_cost_curve", "holding_cost", False),
    ("mart_service_cost_curve", "order_cost", False),
    ("mart_service_cost_curve", "lost_margin", False),
    ("mart_service_cost_curve", "cost_delta_vs_static", False)
], title="Simulation Results Table across Target Service Levels (85% to 99.9%)")
save_visual("page_simulation", tbl_sim_summary)

print("All 4 pages and visuals built successfully!")
