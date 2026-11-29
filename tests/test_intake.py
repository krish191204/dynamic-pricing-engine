from pathlib import Path

from app.intake import read_sales_report
from app.orchestrator import run_analysis

SAMPLE = Path(__file__).resolve().parents[1] / "data" / "sample_sales.csv"


def test_reads_a_titled_sales_report_with_revenue():
    text = """Weekly sales report
Store: North
Week ending\tUnits sold\tSales
2024-08-02\t20\t2000
2024-08-09\t20\t2000
2024-08-16\t22\t2200
2024-08-23\t24\t2400
2024-08-30\t30\t3000
"""
    rows, note, _warnings = read_sales_report(text, "Milk", None)
    assert len(rows) == 5
    assert rows[0].unit_price == 100
    assert "Units sold" in note


def test_asks_for_a_price_when_the_report_has_none(tmp_path: Path):
    path = tmp_path / "qty-only.txt"
    path.write_text(
        "Order date,Qty\n2024-08-05,10\n2024-08-12,10\n2024-08-19,10\n2024-08-26,12\n",
        encoding="utf-8",
    )
    result = run_analysis(
        str(path),
        "Bread",
        40,
        1,
        weeks_until_value_loss=2,
        competitor_price=2,
        sales_drop_percent=10,
    )
    assert any("current price" in error for error in result["errors"])


def test_uci_style_header_loads():
    text = """InvoiceNo,StockCode,Description,Quantity,InvoiceDate,UnitPrice
536365,85123A,WHITE MUG,6,01/12/2010 08:26,2.55
536365,71053,WHITE MUG,6,08/12/2010 08:26,2.55
536366,84406B,CREAM CUP,8,15/12/2010 08:26,2.75
536367,84406B,CREAM CUP,6,22/12/2010 08:26,2.75
"""
    rows, note, _warnings = read_sales_report(text, "MUG", None)
    assert len(rows) == 4
    assert "InvoiceDate" in note
    assert rows[0].invoice == "536365"


def test_existing_sample_still_loads():
    rows, note, _warnings = read_sales_report(SAMPLE.read_text(encoding="utf-8"), "JACKET-01", None)
    assert len(rows) == 16
    assert "quantity" in note or "Quantity" in note or "quantity" in note.lower()


def test_a_typed_product_name_beats_a_one_off_sku():
    # Adidas-style: SKU is first, and each code appears once. The name repeats.
    text = """Order_Date,SKU,Product_Name,Units_Sold,Unit_Price
2024-06-03,AD-1,Primegreen Jacket,2,80
2024-06-10,AD-2,Primegreen Jacket,3,80
2024-06-17,AD-9,Stan Smith,4,90
2024-06-24,AD-3,Primegreen Jacket,1,80
2024-07-01,AD-4,Primegreen Jacket,2,82
"""
    rows, note, _warnings = read_sales_report(text, "Primegreen Jacket", None)
    assert "Product_Name" in note
    named = [row for row in rows if row.product_code == "Primegreen Jacket"]
    assert len(named) == 4
    coded, _note, _warnings = read_sales_report(text, "AD-1", None)
    assert [row.product_code for row in coded if row.product_code == "AD-1"] == ["AD-1"]


def test_compact_date_and_product_description():
    text = """Date,Product_ID,Quantity,Unit_Price,Product_Description
20210601,321,1,40,Cycling Jerseys
20210608,261,4,32,Casual Shirts
20210615,251,3,30,Jeans
20210622,252,1,41,Jeans
"""
    rows, note, _warnings = read_sales_report(text, "Jeans", None)
    jeans = [row for row in rows if row.product_code == "Jeans"]
    assert len(jeans) == 2
    assert jeans[0].sold_on.isoformat() == "2021-06-15"
    assert "Product_Description" in note


def test_a_zero_sales_amount_is_one_warning():
    text = """Order_Date,Product_Name,Units_Sold,Unit_Price,Sales_Amount
2024-06-03,Classic Tee,1,100,0
2024-06-10,Classic Tee,2,110,0
2024-06-17,Wrap Dress,1,200,0
2024-06-24,Classic Tee,1,105,105
"""
    _rows, _note, warnings = read_sales_report(text, "Classic Tee", None)
    assert warnings == ["2 rows have a sales amount of 0. The unit price was used."]


def test_many_amount_mismatches_collapse_to_the_named_product():
    lines = ["Date,Product,Units sold,Unit price,Sales"]
    for index, day in enumerate(["2024-06-03", "2024-06-10", "2024-06-17", "2024-06-24"]):
        lines.append(f"{day},Jacket,{index + 1},10,{index + 50}")
        lines.append(f"{day},Hat,1,5,99")
    _rows, _note, warnings = read_sales_report("\n".join(lines) + "\n", "Jacket", None)
    assert warnings == [
        "4 rows: sales amount does not equal units × unit price. The unit price was used."
    ]


def test_a_missing_quantity_names_the_header():
    text = "Customer Reference ID,Item Purchased,Purchase Amount (USD),Date Purchase\n4018,Handbag,4619,2023-02-05\n"
    try:
        read_sales_report(text, "Handbag", None)
    except ValueError as error:
        message = str(error)
    else:
        raise AssertionError("expected a missing quantity")
    assert "date purchase" in message
    assert "units sold" in message


def test_another_products_date_is_not_listed_on_this_one():
    text = """Date,Product,Qty,Price
2025-02-03,Jacket,2,10
2025-02-10,Jacket,2,10
2025-02-17,Jacket,2,10
2025-02-24,Jacket,2,10
02-04-2025,Hat,1,10
"""
    _rows, _note, warnings = read_sales_report(text, "Jacket", None)
    assert warnings == []


def test_a_return_does_not_become_an_amount_warning():
    text = """Date,Product,Units sold,Unit price,Sales
2024-06-03,Jacket,1,10,0
2024-06-10,Jacket,-2,10,5
2024-06-17,Jacket,1,10,10
2024-06-24,Jacket,1,10,10
"""
    _rows, _note, warnings = read_sales_report(text, "Jacket", None)
    assert warnings == ["One row has a sales amount of 0. The unit price was used."]
