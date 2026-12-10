# Generated the initial M5.Report layout. The report has since been edited in Power BI Desktop
# and by hand (see powerbi/README.md); re-running this overwrites those changes.
import json
import os
import shutil

report_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "M5.Report")
themes_dir = os.path.join(report_dir, "StaticResources", "SharedResources", "BuiltInThemes")
os.makedirs(themes_dir, exist_ok=True)

# Custom executive theme with the user's requested policy colors:
# P0: gray (#64748B), P1: blue (#2563EB), P2: orange (#F97316), P2_ma: purple (#8B5CF6)
custom_theme = {
    "name": "M5ExecutiveInventoryTheme",
    "dataColors": [
        "#2563EB",  # P1 Blue
        "#F97316",  # P2 Orange
        "#64748B",  # P0 Slate Gray
        "#8B5CF6",  # P2_ma Purple
        "#10B981",  # Emerald Green (Savings / Fill rate)
        "#0EA5E9",  # Cyan Blue
        "#EF4444",  # Lost Margin Red
        "#F59E0B"   # Amber
    ],
    "foreground": "#0F172A",
    "background": "#FFFFFF",
    "foregroundNeutralSecondary": "#475569",
    "backgroundLight": "#F8FAFC",
    "foregroundNeutralTertiary": "#94A3B8",
    "backgroundNeutral": "#F1F5F9",
    "tableAccent": "#2563EB",
    "maximum": "#10B981",
    "center": "#F59E0B",
    "minimum": "#EF4444",
    "bad": "#EF4444",
    "neutral": "#F59E0B",
    "good": "#10B981",
    "visualStyles": {
        "page": {
            "*": {
                "background": [
                    {
                        "color": {"solid": {"color": "#F8FAFC"}},
                        "transparency": 0
                    }
                ],
                "outspace": [
                    {
                        "color": {"solid": {"color": "#F1F5F9"}}
                    }
                ]
            }
        },
        "*": {
            "*": {
                "background": [
                    {
                        "show": True,
                        "color": {"solid": {"color": "#FFFFFF"}},
                        "transparency": 0
                    }
                ],
                "border": [
                    {
                        "show": True,
                        "color": {"solid": {"color": "#E2E8F0"}},
                        "radius": 10
                    }
                ],
                "dropShadow": [
                    {
                        "show": True,
                        "color": {"solid": {"color": "#0F172A"}},
                        "transparency": 95,
                        "position": "Outer",
                        "preset": "BottomRight"
                    }
                ],
                "title": [
                    {
                        "show": True,
                        "fontFamily": "Segoe UI Semibold",
                        "fontSize": 13,
                        "fontColor": {"solid": {"color": "#0F172A"}}
                    }
                ]
            }
        }
    }
}

theme_path = os.path.join(themes_dir, "AccessibleDefault.json")
with open(theme_path, "w", encoding="utf-8") as f:
    json.dump(custom_theme, f, indent=2)

# Update report.json to reference customTheme
rep_json_path = os.path.join(report_dir, "definition", "report.json")
with open(rep_json_path, "r", encoding="utf-8") as f:
    rep_data = json.load(f)

rep_data["themeCollection"]["customTheme"] = {
    "name": "AccessibleDefault",
    "reportVersionAtImport": {
        "visual": "2.14.0",
        "report": "3.4.0",
        "page": "2.3.1"
    },
    "type": "SharedResources"
}

# Update resourcePackages
pkg_items = rep_data["resourcePackages"][0]["items"]
if not any(item.get("name") == "AccessibleDefault" for item in pkg_items):
    pkg_items.append({
        "name": "AccessibleDefault",
        "path": "BuiltInThemes/AccessibleDefault.json",
        "type": "CustomTheme"
    })

with open(rep_json_path, "w", encoding="utf-8") as f:
    json.dump(rep_data, f, indent=2)

print("Custom theme registered and applied to M5.Report!")
