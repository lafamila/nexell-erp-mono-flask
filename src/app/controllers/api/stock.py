from flask import Blueprint, g, current_app, render_template, redirect, request, make_response, jsonify, send_file, Response, url_for, session
from .services import project_service as prj
from .services import member_service as mber
from .services import stock_service as st
from app.connectors import DB
from app.helpers import session_helper
from app.helpers.monthly_edit_helper import (
    get_monthly_edit_target_date,
    has_monthly_edit_access,
    is_monthly_edit_window,
    parse_monthly_value,
)
from .services import set_menu
import json
import os
from datetime import datetime
from pytz import timezone

bp = Blueprint('api_stock', __name__, url_prefix='/api/stock')

@bp.before_request
def connect():
    g.db = DB()
    g.curs = g.db.cursor()

@bp.after_request
def disconnect(response):
    if response.status_code != 500:
        g.db.commit()

    g.curs.close()
    g.db.close()
    return response


@bp.route('/ajax_get_inventory_datatable_search', methods=['POST'])
def ajax_get_inventory_datatable_search():
    try:
        params = request.form.to_dict()
        result = st.get_stock_datatable_search(params)
        return jsonify(result)
    except Exception as e:
        print(e)
        return make_response(str(e), 500)


@bp.route('/ajax_get_inventory_dp_datatable_search', methods=['POST'])
def ajax_get_inventory_dp_datatable_search():
    try:
        params = request.form.to_dict()
        result = st.get_stock_dp_datatable_search(params)
        return jsonify(result)
    except Exception as e:
        print(e)
        return make_response(str(e), 500)


@bp.route('/get_stock_info', methods=['GET'])
def get_stock_info():
    try:
        stock_sns = request.args.get("stock_sns")
        stock_sns = stock_sns.split(",")
        result = []
        for stock_sn in stock_sns:
            params = {"s_stock_sn" : stock_sn}
            data = st.get_stock(params)
            result.append(data)
        return jsonify(result)
    except Exception as e:
        print(e)
        return make_response(str(e), 500)

@bp.route('/ajax_get_inventory_datatable_ts', methods=['POST'])
def ajax_get_inventory_datatable_ts():
    try:
        params = request.form.to_dict()
        result = st.get_stock_datatable(params, 1)
        result['summary'] = st.get_stock_summary(params, 1)
        return jsonify(result)
    except Exception as e:
        print(e)
        return make_response(str(e), 500)

@bp.route('/ajax_get_inventory_datatable_bi', methods=['POST'])
def ajax_get_inventory_datatable_bi():
    try:
        params = request.form.to_dict()
        result = st.get_stock_datatable(params, 2)
        result['summary'] = st.get_stock_summary(params, 2)

        return jsonify(result)
    except Exception as e:
        print(e)
        return make_response(str(e), 500)

@bp.route('/ajax_get_stock_log', methods=['GET'])
def ajax_get_stock_log():
    try:
        params = request.args.to_dict()
        result = dict()
        result['summary'] = st.get_stock(params)
        result['log'] = st.get_stock_log(params)
        result['status'] = True
        return jsonify(result)
    except Exception as e:
        print(e)
        return make_response(str(e), 500)

@bp.route('/ajax_delete_stock_log', methods=['GET'])
def ajax_delete_stock_log():
    try:
        params = request.args.to_dict()
        result = dict()
        st.delete_stock_log(params)
        result['status'] = True
        return jsonify(result)
    except Exception as e:
        print(e)
        return make_response(str(e), 500)

@bp.route('/ajax_get_stock_list', methods=['GET'])
def ajax_get_stock_list():
    try:
        params = request.args.to_dict()
        result = dict()
        result['data'] = st.get_stock_list(params, None)
        result['mData'] = st.get_stock_list(params, None, reserved=True)
        result['status'] = True
        return jsonify(result)
    except Exception as e:
        print(e)
        return make_response(str(e), 500)

@bp.route('/ajax_get_stock_list_bi', methods=['GET'])
def ajax_get_stock_list_bi():
    try:
        params = request.args.to_dict()
        result = dict()
        result['data'] = st.get_stock_list(params, 2)
        result['mData'] = st.get_stock_list(params, 2, reserved=True)
        result['status'] = True
        return jsonify(result)
    except Exception as e:
        print(e)
        return make_response(str(e), 500)

@bp.route('/ajax_get_stock_list_ts', methods=['GET'])
def ajax_get_stock_list_ts():
    try:
        params = request.args.to_dict()
        result = dict()
        result['data'] = st.get_stock_list(params, 1)
        result['mData'] = st.get_stock_list(params, 1, reserved=True)
        result['status'] = True
        return jsonify(result)
    except Exception as e:
        print(e)
        return make_response(str(e), 500)

@bp.route('/ajax_get_contract', methods=['GET'])
def ajax_get_contract():
    try:
        params = request.args.to_dict()
        result = dict()
        result['data'] = prj.get_contract(params)
        if result['data']:
            extra_params = dict()
            extra_params['s_cntrct_sn'] = result['data']['cntrct_sn']
            result['inventory'] = st.get_out_list(extra_params)
        result['status'] = True
        return jsonify(result)
    except Exception as e:
        print(e)
        return make_response(str(e), 500)

@bp.route('/ajax_insert_delete', methods=['POST'])
def ajax_insert_delete():
    try:
        params = request.form.to_dict()
        item_sns = request.form.getlist("item_sn[]")
        for item_sn in item_sns:
            st.insert_log(item_sn, 4, None, None, params['ddt_man'])
            st.update_stock_rm(item_sn, params['rm'])
        return jsonify({"status": True, "message": "성공적으로 처리되었습니다."})
    except Exception as e:
        print(e)
        return make_response(str(e), 500)

@bp.route('/ajax_insert_memo', methods=['POST'])
def ajax_insert_memo():
    try:
        params = request.form.to_dict()
        item_sns = request.form.getlist("item_sn[]")
        for item_sn in item_sns:
            st.update_stock_rm(item_sn, params['rm'])
        return jsonify({"status": True, "message": "성공적으로 처리되었습니다."})
    except Exception as e:
        print(e)
        return make_response(str(e), 500)


@bp.route('/ajax_insert_return', methods=['POST'])
def ajax_insert_return():
    try:
        params = request.form.to_dict()
        item_sns = request.form.getlist("item_sn[]")
        for item_sn in item_sns:
            st.insert_log(item_sn, 1, params['invn_sttus_code'], None, params['ddt_man'])
        return jsonify({"status": True, "message": "성공적으로 처리되었습니다."})
    except Exception as e:
        print(e)
        return make_response(str(e), 500)


@bp.route('/ajax_get_stock_report', methods=['GET'])
def ajax_get_stock_report():
    try:
        params = request.args.to_dict()
        result = dict()
        result['summary'] = st.get_stock_report(params)
        result['list'] = st.get_stock_report_list(params)

        return result
    except Exception as e:
        print(e)
        return make_response(str(e), 500)

@bp.route('/ajax_get_built_month', methods=['GET'])
def ajax_get_built_month():
    try:
        params = request.args.to_dict()
        result = dict()
        result['data'] = st.get_built_month(params)
        result['status'] = True
        return jsonify(result)
    except Exception as e:
        print(e)
        return make_response(str(e), 500)

@bp.route('/ajax_get_built_month_sales', methods=['GET'])
def ajax_get_built_month_sales():
    try:
        params = request.args.to_dict()
        result = dict()
        result['data'] = st.get_built_month_sales(params)
        result['status'] = True
        return jsonify(result)
    except Exception as e:
        print(e)
        return make_response(str(e), 500)

@bp.route('/ajax_get_stock_month', methods=['GET'])
def ajax_get_stock_month():
    try:
        params = request.args.to_dict()
        result = dict()
        if "invn_type" in params:
            result['data'] = st.get_stock_month(params)
        else:
            result['data'] = list()
            for i in range(1, 3):
                params['invn_type'] = i
                result['data'].append(st.get_stock_month(params))

        result['status'] = True
        return jsonify(result)
    except Exception as e:
        print(e)
        return make_response(str(e), 500)


@bp.route('/ajax_update_stock_month', methods=['POST'])
@session_helper.session_check
def ajax_update_stock_month():
    params = request.get_json(silent=True) or request.form.to_dict()
    scope = params.get("scope", "").upper()
    expected_member_sn = {"BI": 26, "TS": 19}.get(scope)
    if expected_member_sn is None:
        return jsonify({"status": False, "message": "수정할 수 없는 재고 구분입니다."}), 400
    if not has_monthly_edit_access(expected_member_sn):
        return jsonify({"status": False, "message": "수정 권한이 없습니다."}), 403
    if not is_monthly_edit_window():
        return jsonify({"status": False, "message": "이번 달 첫 영업일부터 7일 동안만 수정할 수 있습니다."}), 403

    column = params.get("column", "")
    if column not in {"cnt1", "cnt2", "cnt3", "cnt4", "cnt5", "cnt6", "cnt7"}:
        return jsonify({"status": False, "message": "수정할 수 없는 항목입니다."}), 400
    try:
        invn_type = int(params.get("invn_type"))
        value = parse_monthly_value(params.get("value"))
    except (TypeError, ValueError):
        return jsonify({"status": False, "message": "올바른 형식이 아닙니다."}), 400
    if (scope == "BI" and invn_type != 0) or (scope == "TS" and invn_type not in (1, 2)):
        return jsonify({"status": False, "message": "수정할 수 없는 재고 구분입니다."}), 400

    target_date = get_monthly_edit_target_date()
    st.update_stock_month({
        "stdyy": target_date.year,
        "stdmm": target_date.month,
        "invn_type": invn_type,
        "column": column,
        "value": value,
    })
    return jsonify({"status": True, "value": value})
