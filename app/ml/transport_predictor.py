"""
Transport & Service Rate-Contract Pricing Engine.
Designed for rate-per-trip/unit contracts (e.g., TN Aavin Milk Distribution Route tenders).

Key guarantees:
- Never confuses total portal Tender Value with BOQ per-unit Basic Rate.
- Refuses to hallucinate a single rate when required physical/operational inputs are missing.
- Computes deterministic bottom-up OPEX break-even, working-capital lockup, sensitivity,
  and Low/Fair/Safe margin tiers with zero-division guards.
- Provides an ML-ready XGBRegressor + ColumnTransformer wrapper for future HistoricalTransportAward rows.
"""

import logging
import os
from typing import Any, Dict, List, Optional

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from xgboost import XGBRegressor

logger = logging.getLogger(__name__)


class TransportRatePredictor:
    """Bottom-up OPEX + working-capital rate predictor with ML-readiness for transport contracts."""

    REQUIRED_OPERATIONAL_INPUTS = [
        'route_distance_km',
        'trips_per_day',
        'diesel_price_per_liter',
        'vehicle_mileage_kmpl',
    ]

    MIN_ML_TRAINING_ROWS = 25

    NUMERICAL_FEATURES = [
        'contract_duration_years',
        'tender_value_inr',
        'route_distance_km',
        'trips_per_day',
        'payload_tons',
        'diesel_price_per_liter',
    ]
    BOOLEAN_FEATURES = ['puf_required']
    CATEGORICAL_FEATURES = ['authority', 'district']

    def __init__(self, model_dir: str = 'trained_models'):
        self.model_dir = model_dir
        self.ml_model = None
        self.ml_preprocessor = None
        self.ml_loaded = False
        self._try_load_ml()

    def _try_load_ml(self):
        model_path = os.path.join(self.model_dir, 'transport_rate_model.joblib')
        prep_path = os.path.join(self.model_dir, 'transport_preprocessor.joblib')
        if os.path.exists(model_path) and os.path.exists(prep_path):
            try:
                self.ml_model = joblib.load(model_path)
                self.ml_preprocessor = joblib.load(prep_path)
                self.ml_loaded = True
            except Exception as exc:
                logger.warning("Failed to load transport ML model: %s", exc)

    def train_from_awards(self, awards_df: pd.DataFrame) -> Dict[str, Any]:
        """Train XGBRegressor + ColumnTransformer once sufficient real awarded L1 records exist."""
        if awards_df is None or len(awards_df) < self.MIN_ML_TRAINING_ROWS:
            return {
                'trained': False,
                'reason': f"Need at least {self.MIN_ML_TRAINING_ROWS} historical awarded L1 rows; found {0 if awards_df is None else len(awards_df)}.",
            }

        df = awards_df.copy()
        for col in self.NUMERICAL_FEATURES:
            df[col] = pd.to_numeric(df.get(col), errors='coerce').fillna(0.0)
        df['puf_required'] = df.get('puf_required', True).astype(bool).astype(int)
        for col in self.CATEGORICAL_FEATURES:
            df[col] = df.get(col, 'unknown').fillna('unknown').astype(str)

        X = df[self.NUMERICAL_FEATURES + self.BOOLEAN_FEATURES + self.CATEGORICAL_FEATURES]
        y = pd.to_numeric(df['awarded_l1_rate_per_trip'], errors='coerce').values

        preprocessor = ColumnTransformer(
            transformers=[
                ('num', StandardScaler(), self.NUMERICAL_FEATURES + self.BOOLEAN_FEATURES),
                ('cat', OneHotEncoder(handle_unknown='ignore', sparse_output=False), self.CATEGORICAL_FEATURES),
            ]
        )
        X_t = preprocessor.fit_transform(X)
        model = XGBRegressor(
            n_estimators=150,
            max_depth=5,
            learning_rate=0.08,
            random_state=42,
        ).fit(X_t, y)

        os.makedirs(self.model_dir, exist_ok=True)
        joblib.dump(model, os.path.join(self.model_dir, 'transport_rate_model.joblib'))
        joblib.dump(preprocessor, os.path.join(self.model_dir, 'transport_preprocessor.joblib'))
        self.ml_model = model
        self.ml_preprocessor = preprocessor
        self.ml_loaded = True
        return {'trained': True, 'rows': len(df)}

    def compute_implied_department_rates(
        self,
        tender_value_inr: Optional[float],
        contract_duration_years: float = 2.0,
        extension_max_pct: float = 25.0,
        operating_days_per_year: int = 365,
        custom_trips_per_day: Optional[float] = None,
    ) -> Dict[str, Any]:
        """
        Translate portal total Tender Value into implied per-trip rates under candidate trip definitions.
        Never treats Tender Value as the per-trip BOQ Basic Rate.
        """
        years = max(float(contract_duration_years or 2.0), 0.25)
        days_per_year = max(int(operating_days_per_year or 365), 1)
        total_days = years * days_per_year
        ext_pct = float(extension_max_pct or 0.0)

        max_extended_value = (
            round(float(tender_value_inr) * (1.0 + ext_pct / 100.0), 2)
            if tender_value_inr and tender_value_inr > 0
            else None
        )

        candidate_trips = [1.0, 2.0]
        if custom_trips_per_day and custom_trips_per_day > 0 and custom_trips_per_day not in candidate_trips:
            candidate_trips.append(float(custom_trips_per_day))

        sensitivity = []
        for tpd in sorted(candidate_trips):
            total_trips = total_days * tpd
            implied_rate = (
                round(float(tender_value_inr) / total_trips, 2)
                if tender_value_inr and tender_value_inr > 0 and total_trips > 0
                else None
            )
            label = (
                '1 combined trip/day (Morning + Evening counted as 1 Trip)'
                if tpd == 1.0
                else ('2 trips/day (Morning & Evening billed separately)' if tpd == 2.0 else f'{tpd} trips/day')
            )
            sensitivity.append({
                'trips_per_day': tpd,
                'assumption': label,
                'total_contract_trips': round(total_trips, 1),
                'implied_rate_per_trip_inr': implied_rate,
            })

        return {
            'portal_tender_value_inr': tender_value_inr,
            'contract_duration_years': years,
            'extension_max_pct': ext_pct,
            'max_extended_contract_value_inr': max_extended_value,
            'sensitivity': sensitivity,
        }

    def compute_working_capital_summary(
        self,
        financials: Dict[str, Any],
        daily_cash_opex_inr: Optional[float] = None,
        billing_delay_days: int = 20,
    ) -> Dict[str, Any]:
        """Calculate upfront cash needed, locked deposits (0% interest), and compliance outlays."""
        emd_inr = float(financials.get('emd_amount_inr') or 20000.0)
        sd_total_inr = float(financials.get('security_deposit_inr') or 50000.0)
        sd_balance_due = max(0.0, sd_total_inr - emd_inr)
        stamp_paper = float(financials.get('stamp_paper_inr') or 500.0)
        indemnity_bond = float(financials.get('indemnity_bond_inr') or 500.0)
        assoc_fee = float(financials.get('associate_member_fee_inr') or 100.0)
        hold_months = int(financials.get('sd_refund_hold_months') or 6)

        compliance_fixed_fees = stamp_paper + indemnity_bond + assoc_fee
        first_bill_buffer = (
            round(float(daily_cash_opex_inr) * max(int(billing_delay_days or 20), 0), 2)
            if daily_cash_opex_inr is not None
            else None
        )

        return {
            'emd_at_bid_inr': round(emd_inr, 2),
            'sd_total_required_inr': round(sd_total_inr, 2),
            'sd_balance_due_within_15_days_inr': round(sd_balance_due, 2),
            'sd_interest_rate_pct': 0.0,
            'sd_refund_hold_months_post_contract': hold_months,
            'stamp_and_membership_fees_inr': round(compliance_fixed_fees, 2),
            'total_locked_deposit_plus_fees_inr': round(sd_total_inr + compliance_fixed_fees, 2),
            'first_payout_opex_buffer_inr': first_bill_buffer,
            'total_estimated_upfront_working_capital_inr': (
                round(sd_total_inr + compliance_fixed_fees + (first_bill_buffer or 0.0), 2)
                if first_bill_buffer is not None
                else round(sd_total_inr + compliance_fixed_fees, 2)
            ),
            'notes': [
                'First fortnightly hire bill is blocked until full Rs. 50,000 SD and Transit Insurance copy are submitted.',
                f'Rs. {int(sd_total_inr):,} SD earns 0% interest and is held {hold_months} months post-contract until annual audit and No-Due Certificates.',
            ],
        }

    def estimate(
        self,
        operational_inputs: Dict[str, Any],
        financials: Optional[Dict[str, Any]] = None,
        boq_metadata: Optional[Dict[str, Any]] = None,
        contract_duration_years: float = 2.0,
        extension_max_pct: float = 25.0,
    ) -> Dict[str, Any]:
        """
        Compute per-trip bid pricing or strictly refuse with missing-input guidance.
        """
        financials = financials or {}
        boq_metadata = boq_metadata or {}

        # Extract and validate required operational inputs
        missing_required: List[str] = []
        cleaned_req: Dict[str, float] = {}
        for field in self.REQUIRED_OPERATIONAL_INPUTS:
            val = operational_inputs.get(field)
            try:
                num = float(val) if val is not None and val != '' else None
            except (TypeError, ValueError):
                num = None
            if num is None or num <= 0:
                missing_required.append(field)
            else:
                cleaned_req[field] = num

        operating_days_per_year = max(int(operational_inputs.get('operating_days_per_year') or 365), 1)
        years = max(float(contract_duration_years or 2.0), 0.25)
        tender_value_inr = financials.get('tender_value_inr')
        custom_tpd = cleaned_req.get('trips_per_day')

        implied_info = self.compute_implied_department_rates(
            tender_value_inr=tender_value_inr,
            contract_duration_years=years,
            extension_max_pct=extension_max_pct,
            operating_days_per_year=operating_days_per_year,
            custom_trips_per_day=custom_tpd,
        )

        # Strict Missing-Input Guardrail: NEVER hallucinate a single rate
        if missing_required:
            wc = self.compute_working_capital_summary(
                financials,
                daily_cash_opex_inr=None,
                billing_delay_days=int(operational_inputs.get('billing_delay_days') or 20),
            )
            return {
                'tender_type': 'transport_rate_contract',
                'status': 'NEEDS_USER_INPUT',
                'prediction_mode': 'INSUFFICIENT_OPERATIONAL_DATA',
                'confidence': 'LOW',
                'missing_required_inputs': missing_required,
                'predicted_rate_per_trip_inr': None,
                'implied_department_rate': implied_info,
                'working_capital_summary': wc,
                'warnings': [
                    f"Cannot compute reliable per-trip bid without required operational inputs: {', '.join(missing_required)}.",
                    'Portal Tender Value is an aggregate ceiling, NOT the BOQ Basic Rate per Trip.',
                ],
            }

        # Safe positive denominators guaranteed here
        route_km = cleaned_req['route_distance_km']
        trips_per_day = cleaned_req['trips_per_day']
        diesel_price = cleaned_req['diesel_price_per_liter']
        mileage_kmpl = cleaned_req['vehicle_mileage_kmpl']

        annual_trips = operating_days_per_year * trips_per_day
        total_contract_trips = years * annual_trips

        # Optional / configurable cost inputs with explicit zero-safe handling
        driver_monthly = max(0.0, float(operational_inputs.get('driver_monthly_wage') or 0.0))
        helper_monthly = max(0.0, float(operational_inputs.get('helper_monthly_wage') or 0.0))
        loader_per_trip = max(0.0, float(operational_inputs.get('loader_cost_per_trip') or 0.0))
        toll_per_trip = max(0.0, float(operational_inputs.get('toll_per_trip') or 0.0))
        monthly_maint = max(0.0, float(operational_inputs.get('monthly_maintenance_inr') or 0.0))
        tyre_per_km = max(0.0, float(operational_inputs.get('tyre_cost_per_km') or 0.0))
        motor_ins_annual = max(0.0, float(operational_inputs.get('motor_insurance_annual_inr') or 0.0))
        transit_ins_annual = max(0.0, float(operational_inputs.get('transit_insurance_annual_inr') or 0.0))
        tax_fc_permit_annual = max(0.0, float(operational_inputs.get('road_tax_fc_permit_annual_inr') or 0.0))
        vehicle_emi_monthly = max(0.0, float(operational_inputs.get('vehicle_emi_or_depr_monthly_inr') or 0.0))
        epf_esi_applicable = bool(operational_inputs.get('epf_esi_applicable', True))
        puf_capex = max(0.0, float(operational_inputs.get('puf_fabrication_cost_inr') or 0.0))
        fittings_capex = max(0.0, float(operational_inputs.get('gps_branding_mailbox_fssai_cost_inr') or 0.0))
        wc_interest_pct = max(0.0, float(operational_inputs.get('working_capital_interest_pct') or 12.0))
        billing_delay_days = max(0, int(operational_inputs.get('billing_delay_days') or 20))
        target_margin_pct = max(0.0, float(operational_inputs.get('target_margin_pct') or 12.0))

        # Track optional missing inputs for confidence disclosure
        optional_zero_warnings = []
        if driver_monthly == 0:
            optional_zero_warnings.append('driver_monthly_wage is 0 (verify crew wage input)')
        if vehicle_emi_monthly == 0:
            optional_zero_warnings.append('vehicle_emi_or_depr_monthly_inr is 0 (verify fleet depreciation)')

        # Bottom-up OPEX breakdown (INR per Trip)
        fuel_per_trip = (route_km / mileage_kmpl) * diesel_price
        wages_annual = (driver_monthly + helper_monthly) * 12.0
        wages_per_trip = wages_annual / annual_trips
        # Employer statutory EPF (~13%) + ESI (~3.25%) = 16.25% on wages when applicable
        epf_esi_per_trip = (wages_annual * 0.1625) / annual_trips if epf_esi_applicable else 0.0
        maint_tyre_per_trip = ((monthly_maint * 12.0) / annual_trips) + (route_km * tyre_per_km)
        insurance_per_trip = (motor_ins_annual + transit_ins_annual) / annual_trips
        tax_fc_per_trip = tax_fc_permit_annual / annual_trips
        capital_per_trip = (vehicle_emi_monthly * 12.0) / annual_trips

        stamp_indemnity_assoc = (
            float(financials.get('stamp_paper_inr') or 500.0)
            + float(financials.get('indemnity_bond_inr') or 500.0)
            + float(financials.get('associate_member_fee_inr') or 100.0)
        )
        amortized_compliance_per_trip = (puf_capex + fittings_capex + stamp_indemnity_assoc) / total_contract_trips

        direct_opex_per_trip = (
            fuel_per_trip
            + wages_per_trip
            + epf_esi_per_trip
            + loader_per_trip
            + toll_per_trip
            + maint_tyre_per_trip
            + insurance_per_trip
            + tax_fc_per_trip
            + capital_per_trip
            + amortized_compliance_per_trip
        )

        # Working capital carrying cost:
        # 1) Interest on locked Security Deposit across contract + 6m hold (spread over contract trips)
        sd_total = float(financials.get('security_deposit_inr') or 50000.0)
        sd_hold_years = years + (int(financials.get('sd_refund_hold_months') or 6) / 12.0)
        sd_interest_total = sd_total * (wc_interest_pct / 100.0) * sd_hold_years
        # 2) Financing receivable lag on fortnightly billing cycle
        receivable_interest_per_trip = direct_opex_per_trip * (wc_interest_pct / 100.0) * (billing_delay_days / 365.0)
        wc_interest_per_trip = (sd_interest_total / total_contract_trips) + receivable_interest_per_trip

        break_even_per_trip = direct_opex_per_trip + wc_interest_per_trip

        # Risk contingency: 3% SLA penalty/spoilage/tub buffer + 4% intra-year diesel volatility buffer
        penalty_risk_buffer = break_even_per_trip * 0.03
        diesel_lag_buffer = fuel_per_trip * 0.04
        risk_adjusted_break_even = break_even_per_trip + penalty_risk_buffer + diesel_lag_buffer

        low_margin_bid = risk_adjusted_break_even * 1.05
        fair_margin_bid = risk_adjusted_break_even * (1.0 + target_margin_pct / 100.0)
        safe_margin_bid = risk_adjusted_break_even * 1.18

        # Optional ML prediction blend if historical awards model is trained
        ml_rate = None
        prediction_mode = 'DETERMINISTIC_BOTTOM_UP'
        if self.ml_loaded:
            try:
                row = pd.DataFrame([{
                    'contract_duration_years': years,
                    'tender_value_inr': float(tender_value_inr or 0.0),
                    'route_distance_km': route_km,
                    'trips_per_day': trips_per_day,
                    'payload_tons': float(operational_inputs.get('payload_tons') or 2.5),
                    'diesel_price_per_liter': diesel_price,
                    'puf_required': 1,
                    'authority': str(operational_inputs.get('authority') or 'unknown'),
                    'district': str(operational_inputs.get('district') or 'unknown'),
                }])
                ml_rate = round(float(self.ml_model.predict(self.ml_preprocessor.transform(row))[0]), 2)
                prediction_mode = 'ML_HYBRID'
            except Exception as exc:
                logger.warning("Transport ML inference skipped: %s", exc)

        daily_cash_opex = (
            fuel_per_trip + wages_per_trip + epf_esi_per_trip + loader_per_trip + toll_per_trip + maint_tyre_per_trip
        ) * trips_per_day
        wc_summary = self.compute_working_capital_summary(
            financials,
            daily_cash_opex_inr=daily_cash_opex,
            billing_delay_days=billing_delay_days,
        )

        # Compare against implied department ceiling rate for the chosen trips_per_day
        matching_implied = next(
            (s['implied_rate_per_trip_inr'] for s in implied_info['sensitivity'] if s['trips_per_day'] == trips_per_day),
            None,
        )
        warnings = list(optional_zero_warnings)
        if matching_implied is not None and break_even_per_trip > matching_implied:
            warnings.append(
                f"Break-even cost (Rs. {break_even_per_trip:,.2f}/trip) exceeds implied department ceiling "
                f"(Rs. {matching_implied:,.2f}/trip at {trips_per_day} trips/day)."
            )
        if boq_metadata.get('tax_column_ambiguous'):
            warnings.append(
                'BOQ contains hidden columns between Basic Rate and Total Including Taxes. Confirm GST inclusion at Pre-Bid.'
            )

        return {
            'tender_type': 'transport_rate_contract',
            'status': 'OK',
            'prediction_mode': prediction_mode,
            'confidence': 'MEDIUM' if not optional_zero_warnings else 'MEDIUM_WITH_ZERO_DEFAULTS',
            'missing_required_inputs': [],
            'unit': boq_metadata.get('primary_units') or 'Trip Basis',
            'total_contract_trips': round(total_contract_trips, 1),
            'opex_breakdown_per_trip': {
                'fuel_inr': round(fuel_per_trip, 2),
                'crew_wages_inr': round(wages_per_trip, 2),
                'epf_esi_statutory_inr': round(epf_esi_per_trip, 2),
                'loading_unloading_inr': round(loader_per_trip, 2),
                'tolls_inr': round(toll_per_trip, 2),
                'maintenance_and_tyres_inr': round(maint_tyre_per_trip, 2),
                'motor_and_transit_insurance_inr': round(insurance_per_trip, 2),
                'road_tax_fc_permit_inr': round(tax_fc_per_trip, 2),
                'vehicle_emi_or_depr_inr': round(capital_per_trip, 2),
                'amortized_compliance_capex_inr': round(amortized_compliance_per_trip, 2),
                'working_capital_interest_inr': round(wc_interest_per_trip, 2),
                'penalty_and_diesel_lag_contingency_inr': round(penalty_risk_buffer + diesel_lag_buffer, 2),
            },
            'break_even_rate_per_trip_inr': round(break_even_per_trip, 2),
            'risk_adjusted_break_even_inr': round(risk_adjusted_break_even, 2),
            'recommended_bid_tiers_inr': {
                'low_margin_bid': round(low_margin_bid, 2),
                'fair_margin_bid': round(fair_margin_bid, 2),
                'safe_margin_bid': round(safe_margin_bid, 2),
            },
            'ml_predicted_rate_inr': ml_rate,
            'projected_contract_revenue_fair_inr': round(fair_margin_bid * total_contract_trips, 2),
            'implied_department_rate': implied_info,
            'working_capital_summary': wc_summary,
            'warnings': warnings,
        }
