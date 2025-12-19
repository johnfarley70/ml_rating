#!/usr/bin/env python3
"""
Florida Homeowners Frequency–Severity Model (local version)

- Runs NB (non-cat frequency) and Poisson (named-storm frequency with hazard offset).
- Runs Gamma(log) severity models for non-cat and named-storm.
- Computes pure premiums and exports relativities and per-policy results.
- Works with your own CSVs or synthesizes a realistic sample dataset.

USAGE
-----
python fl_ho_model_local.py \
  --policies /path/to/fl_ho_policy.csv \
  --claims /path/to/fl_ho_claims.csv \
  --outdir ./out

If --policies/--claims are omitted or the files are missing/empty, the script will synthesize data.

CSV SCHEMAS
-----------
Policies (per policy-year): required columns
  policy_id, policy_year, exposure_house_years, territory, protection_class,
  construction_type, occupancy_type, fbc_era, roof_cover, roof_shape, roof_age_years,
  distance_to_coast_km, elevation_m, deductible_aop_usd, hurricane_deductible_pct,
  replacement_cost, prior_claims_count_5yr, credit_tier
Optional: has_shutters, has_secondary_water_resistance, wind_borne_debris_region, named_storm_rate

Claims (per claim): required columns
  policy_id, claim_id, loss_date, peril, coverage_part, paid_loss_usd,
  deductible_applied_usd, limit_usd

OUTPUTS
-------
- relativities_all.csv
- pure_premium_by_policy.csv
- relativities_by_territory.csv, relativities_by_fbc_era.csv, relativities_by_roof_cover.csv, relativities_by_roof_shape.csv
- model_fit_summary.txt
"""
import argparse, os, math, sys
import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf

np.random.seed(42)

def synthesize_data(n_policies=6000, start_year=2018, end_year=2024):
    years = np.random.choice(range(start_year, end_year+1), size=n_policies, replace=True)
    territories = np.random.choice(["SEFL","SWFL","NEFL","NWFL","Central"], size=n_policies, p=[0.28,0.18,0.18,0.12,0.24])
    ppc = np.random.choice([1,2,3,4,5,6,7,8,9,10], size=n_policies, p=[0.04,0.06,0.08,0.09,0.1,0.11,0.16,0.16,0.12,0.08])
    constr = np.random.choice(["masonry","frame","mixed"], size=n_policies, p=[0.55,0.36,0.09])
    occup = np.random.choice(["owner","tenant","seasonal"], size=n_policies, p=[0.8,0.15,0.05])
    fbc_era = np.random.choice(["pre2002","2002-2010","2011-2020","2021+"], size=n_policies, p=[0.35,0.28,0.26,0.11])
    roof_cover = np.random.choice(["shingle","tile","metal"], size=n_policies, p=[0.65,0.25,0.10])
    roof_shape = np.random.choice(["hip","gable","flat"], size=n_policies, p=[0.55,0.38,0.07])
    roof_age = np.clip(np.round(np.random.gamma(shape=4., scale=4., size=n_policies)), 0, 50).astype(int)
    shutters = np.random.binomial(1, p=0.42, size=n_policies)
    swr = np.random.binomial(1, p=0.35, size=n_policies)  # secondary water resistance
    garage = np.random.binomial(1, p=0.6, size=n_policies)
    dist_coast = np.round(np.random.exponential(scale=18., size=n_policies), 1)  # km
    elev = np.round(np.maximum(0, np.random.normal(loc=8., scale=5., size=n_policies)),1)
    wbd = np.where(dist_coast <= 16, 1, 0)  # crude wind-borne-debris region flag
    credit = np.random.choice(["A","B","C","D"], size=n_policies, p=[0.35,0.35,0.2,0.1])
    prior5 = np.random.poisson(lam=0.05, size=n_policies)
    prior10cat = np.random.poisson(lam=0.03, size=n_policies)
    exp = np.round(np.random.uniform(0.8,1.2,size=n_policies),3)
    covA = np.round(np.exp(np.random.normal(np.log(325000), 0.45, size=n_policies)), -3)  # Coverage A
    covB = np.round(covA*0.1, -2)
    covC = np.round(covA*0.5, -2)
    covD = np.round(covA*0.2, -2)
    rc = np.round(covA * np.random.uniform(0.9, 1.1, size=n_policies), -2)
    ded_aop = np.random.choice([500,1000,2500,5000], size=n_policies, p=[0.15,0.55,0.2,0.1])
    hur_pct = np.random.choice([0.02,0.05,0.10], size=n_policies, p=[0.55,0.35,0.10])

    # hazard rate proxy: higher near coast; reduced by newer FBC eras and roof features
    base_hazard = 0.20 * np.exp(-dist_coast/22.0)  # approx annual claim rate for named-storm
    era_factor = np.choose(np.array([["pre2002","2002-2010","2011-2020","2021+"].index(e) for e in fbc_era]),
                           [1.00, 0.82, 0.70, 0.62])
    roof_factor = np.where(roof_shape=="hip", 0.85, 1.0) * np.where(roof_cover=="metal", 0.8, 1.0) * (1.0+0.012*np.clip(roof_age,0,40))
    shutters_factor = np.where(shutters==1, 0.85, 1.0)
    named_storm_rate = base_hazard * era_factor * roof_factor * shutters_factor

    # non-cat base frequency (per policy-year)
    nc_base = 0.09
    nc_factor = (1.0 
                 * (1.0 + 0.03*(ppc-5)) 
                 * np.where(constr=="frame", 1.06, 1.0) 
                 * np.where(occup=="seasonal", 1.15, 1.0)
                 * (1.0 + 0.007*np.clip(roof_age,0,40))
                 * np.where(roof_cover=="tile", 0.95, 1.0)
                 * np.where(territories=="SEFL", 1.12, 1.0)
                 * (1.0 + 0.10*(prior5>0))
                 * np.where(credit=="D", 1.12, 1.0)
                )
    nc_lambda = nc_base * nc_factor * exp
    # Draw claim counts
    nc_claims = np.random.poisson(nc_lambda)
    storm_claims = np.random.poisson(named_storm_rate * exp)

    # Build policy frame
    policy = pd.DataFrame({
        "policy_id": np.arange(n_policies)+1,
        "policy_year": years,
        "exposure_house_years": exp,
        "territory": territories,
        "protection_class": ppc,
        "construction_type": constr,
        "occupancy_type": occup,
        "year_built": np.random.choice(range(1965,2024), size=n_policies),
        "fbc_era": fbc_era,
        "stories": np.random.choice([1,2], size=n_policies, p=[0.7,0.3]),
        "sqft": np.round(np.random.normal(2000,600,size=n_policies)).astype(int),
        "roof_shape": roof_shape,
        "roof_cover": roof_cover,
        "roof_age_years": roof_age,
        "has_shutters": shutters,
        "has_secondary_water_resistance": swr,
        "garage_door_strengthened": garage,
        "distance_to_coast_km": dist_coast,
        "elevation_m": elev,
        "wind_borne_debris_region": wbd,
        "coverage_a": covA,
        "coverage_b": covB,
        "coverage_c": covC,
        "coverage_d": covD,
        "deductible_aop_usd": ded_aop,
        "hurricane_deductible_pct": hur_pct,
        "replacement_cost": rc,
        "prior_claims_count_5yr": prior5,
        "prior_cat_claims_count_10yr": prior10cat,
        "credit_tier": credit,
        "cat_aal_usd": np.round(covA * named_storm_rate * 0.08, 2),  # proxy AAL
        "named_storm_rate": named_storm_rate,
        "claim_count_noncat": nc_claims,
        "claim_count_storm": storm_claims,
    })

    # Create claims-level records
    rows = []
    claim_id = 1
    for _, row in policy.iterrows():
        # Non-cat claims
        for _ in range(int(row["claim_count_noncat"])):
            cp = np.random.choice(["A","B","C","D"], p=[0.55,0.1,0.25,0.10])
            mean_nc = 2800 * (row["replacement_cost"]/300000.0)**0.25
            mean_nc *= 1.05 if row["territory"]=="SEFL" else 1.0
            mean_nc *= 0.96 if row["roof_cover"]=="tile" else 1.0
            mean_nc *= 1.03 if row["roof_age_years"]>20 else 1.0
            sev_nc = np.random.gamma(shape=2.0, scale=mean_nc/2.0)
            ded = row["deductible_aop_usd"]
            paid = max(sev_nc - ded, 0.0)
            rows.append({
                "policy_id": row["policy_id"],
                "claim_id": claim_id,
                "loss_date": f"{int(row['policy_year'])}-{np.random.randint(1,13):02d}-{np.random.randint(1,28):02d}",
                "peril": np.random.choice(["fire","theft","nonweather_water","liability"], p=[0.12,0.18,0.60,0.10]),
                "coverage_part": cp,
                "paid_loss_usd": round(paid,2),
                "deductible_applied_usd": float(ded),
                "limit_usd": np.nan,
                "group": "noncat"
            })
            claim_id += 1
        # Named storm claims
        for _ in range(int(row["claim_count_storm"])):
            cp = np.random.choice(["A","B","C","D"], p=[0.70,0.08,0.18,0.04])
            mu = math.log(18000 * (row["replacement_cost"]/300000.0)**0.45 + 1e-9) - 0.5
            sev = np.random.lognormal(mean=mu, sigma=0.9)
            hur_ded = row["hurricane_deductible_pct"] * row["coverage_a"]
            paid = max(sev - hur_ded, 0.0)
            rows.append({
                "policy_id": row["policy_id"],
                "claim_id": claim_id,
                "loss_date": f"{int(row['policy_year'])}-{np.random.randint(6,12):02d}-{np.random.randint(1,28):02d}",
                "peril": "named_storm_wind",
                "coverage_part": cp,
                "paid_loss_usd": round(paid,2),
                "deductible_applied_usd": round(hur_ded,2),
                "limit_usd": np.nan,
                "group": "named_storm"
            })
            claim_id += 1
    claims = pd.DataFrame(rows)
    return policy, claims

def load_csv_safe(path):
    if path and os.path.exists(path) and os.path.getsize(path) > 0:
        return pd.read_csv(path)
    return None

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--policies", type=str, default=None, help="Path to policy CSV")
    parser.add_argument("--claims", type=str, default=None, help="Path to claims CSV")
    parser.add_argument("--outdir", type=str, default="./out", help="Output directory")
    args = parser.parse_args()

    os.makedirs(args.outdir, exist_ok=True)

    pol = load_csv_safe(args.policies) if args.policies else None
    clm = load_csv_safe(args.claims) if args.claims else None

    if pol is None or clm is None or pol.empty or clm.empty:
        print("No usable input provided. Synthesizing a realistic Florida HO sample...")
        pol, clm = synthesize_data()

    # Ensure group column
    grp_default = np.where(clm["peril"].eq("named_storm_wind"), "named_storm", "noncat")
    if "group" in clm.columns:
        clm["group"] = clm["group"].where(~clm["group"].isna(), pd.Series(grp_default, index=clm.index))
    else:
        clm["group"] = grp_default

    # Aggregate claim counts per policy and merge
    agg = clm.groupby(["policy_id","group"]).size().unstack(fill_value=0).reset_index()
    base_cols = [c for c in pol.columns if c not in ["claim_count_noncat","claim_count_storm","noncat","named_storm"]]
    policy = pol[base_cols].copy()
    policy = policy.merge(agg, on="policy_id", how="left").fillna({"noncat":0,"named_storm":0})
    policy.rename(columns={"noncat":"claim_count_noncat","named_storm":"claim_count_storm"}, inplace=True)
    policy["log_exposure"] = np.log(policy["exposure_house_years"].clip(lower=1e-6))

    # Hazard proxy if missing
    if "named_storm_rate" not in policy.columns:
        base_hazard = 0.20 * np.exp(-policy["distance_to_coast_km"]/22.0)
        era_map = {"pre2002":1.0, "2002-2010":0.82, "2011-2020":0.70, "2021+":0.62}
        era_factor = policy["fbc_era"].map(era_map).fillna(0.9)
        roof_factor = np.where(policy["roof_shape"]=="hip", 0.85, 1.0) \
                      * np.where(policy["roof_cover"]=="metal", 0.8, 1.0) \
                      * (1.0+0.012*np.clip(policy["roof_age_years"],0,40))
        shutters_factor = np.where(policy.get("has_shutters", pd.Series(0, index=policy.index))==1, 0.85, 1.0)
        policy["named_storm_rate"] = base_hazard * era_factor * roof_factor * shutters_factor

    # Frequency fits
    freq_nc = smf.glm(
        formula="""
        claim_count_noncat ~ np.log(replacement_cost) + C(territory) + C(protection_class)
        + C(construction_type) + C(occupancy_type) + roof_age_years + C(roof_shape) + C(roof_cover)
        + has_shutters + has_secondary_water_resistance + distance_to_coast_km + elevation_m
        + C(fbc_era) + C(credit_tier) + prior_claims_count_5yr
        """,
        data=policy,
        family=sm.families.NegativeBinomial(alpha=1.0),
        offset=policy["log_exposure"]
    ).fit()

    freq_st = smf.glm(
        formula="""
        claim_count_storm ~ C(territory) + distance_to_coast_km + elevation_m
        + C(wind_borne_debris_region) + C(fbc_era) + roof_age_years + C(roof_cover) + C(roof_shape)
        """,
        data=policy,
        family=sm.families.Poisson(),
        offset=policy["log_exposure"] + np.log(policy["named_storm_rate"].clip(lower=1e-9))
    ).fit()

    policy["pred_freq_noncat"] = freq_nc.predict(policy, offset=policy["log_exposure"])
    policy["pred_freq_storm"] = freq_st.predict(policy, offset=policy["log_exposure"] + np.log(policy["named_storm_rate"].clip(lower=1e-9)))

    # Join predictors onto claim-level for severity
    join_cols = ["policy_id","territory","protection_class","replacement_cost","fbc_era",
                 "roof_cover","roof_shape","roof_age_years","deductible_aop_usd","hurricane_deductible_pct"]
    claims_nc = clm[clm["group"]=="noncat"].merge(policy[join_cols], on="policy_id", how="left")
    claims_st = clm[clm["group"]=="named_storm"].merge(policy[join_cols], on="policy_id", how="left")

    claims_nc_pos = claims_nc[claims_nc["paid_loss_usd"]>0].copy()
    claims_st_pos = claims_st[claims_st["paid_loss_usd"]>0].copy()

    sev_nc = smf.glm(
        formula="""
        paid_loss_usd ~ np.log(replacement_cost) + C(coverage_part) + C(territory)
        + C(protection_class) + roof_age_years + C(roof_shape) + C(roof_cover)
        + deductible_aop_usd
        """,
        data=claims_nc_pos,
        family=sm.families.Gamma(sm.families.links.log())
    ).fit()

    sev_st = smf.glm(
        formula="""
        paid_loss_usd ~ np.log(replacement_cost) + C(coverage_part) + C(fbc_era) + roof_age_years
        + C(roof_cover) + C(roof_shape) + hurricane_deductible_pct
        """,
        data=claims_st_pos,
        family=sm.families.Gamma(sm.families.links.log())
    ).fit()

    def predict_gamma_mean(model, df, ref_cov_part="A"):
        d = df.copy()
        d["coverage_part"] = ref_cov_part
        return model.predict(d)

    policy["pred_sev_noncat"] = predict_gamma_mean(sev_nc, policy)
    policy["pred_sev_storm"] = predict_gamma_mean(sev_st, policy)

    policy["pp_noncat"] = policy["pred_freq_noncat"] * policy["pred_sev_noncat"]
    policy["pp_storm"] = policy["pred_freq_storm"] * policy["pred_sev_storm"]
    policy["pure_premium_total"] = policy["pp_noncat"] + policy["pp_storm"]

    # Relativities
    def coeff_to_relativities(result, prefix):
        coefs = result.params
        rels = []
        for name, val in coefs.items():
            if not name.startswith("C("):
                continue
            try:
                var = name.split("C(")[1].split(")")[0]
                level = name.split("[T.")[1].rstrip("]")
                rels.append((var, level, float(np.exp(val))))
            except Exception:
                continue
        out = pd.DataFrame(rels, columns=["variable","level","relativity"]).sort_values(["variable","level"])
        out["model"] = prefix
        return out

    relativities = pd.concat([
        coeff_to_relativities(freq_nc, "freq_noncat"),
        coeff_to_relativities(freq_st, "freq_storm"),
        coeff_to_relativities(sev_nc, "sev_noncat"),
        coeff_to_relativities(sev_st, "sev_storm"),
    ], ignore_index=True)

    # add baseline rows = 1.00
    def add_reference_levels(df, data_df):
        augmented = df.copy()
        for var in df["variable"].unique():
            if var in data_df.columns:
                levels = sorted(list(pd.Series(data_df[var].astype(str).unique()).dropna()))
                present = df[df["variable"]==var]["level"].astype(str).tolist()
                model_name = df[df["variable"]==var]["model"].iloc[0]
                for lvl in levels:
                    if lvl not in present:
                        augmented.loc[len(augmented)] = [var, lvl, 1.0, model_name]
        return augmented

    relativities = add_reference_levels(relativities, policy)

    # Export
    rels_path = os.path.join(args.outdir, "relativities_all.csv")
    pp_path = os.path.join(args.outdir, "pure_premium_by_policy.csv")
    territory_path = os.path.join(args.outdir, "relativities_by_territory.csv")
    fbc_path = os.path.join(args.outdir, "relativities_by_fbc_era.csv")
    roof_cover_path = os.path.join(args.outdir, "relativities_by_roof_cover.csv")
    roof_shape_path = os.path.join(args.outdir, "relativities_by_roof_shape.csv")
    summary_path = os.path.join(args.outdir, "model_fit_summary.txt")

    relativities.to_csv(rels_path, index=False)
    policy[["policy_id","territory","fbc_era","roof_cover","roof_shape","hurricane_deductible_pct",
            "pred_freq_noncat","pred_sev_noncat","pp_noncat","pred_freq_storm","pred_sev_storm","pp_storm",
            "pure_premium_total"]].to_csv(pp_path, index=False)

    relativities[relativities["variable"]=="territory"].pivot(index="level", columns="model", values="relativity").fillna(1.0).to_csv(territory_path)
    relativities[relativities["variable"]=="fbc_era"].pivot(index="level", columns="model", values="relativity").fillna(1.0).to_csv(fbc_path)
    relativities[relativities["variable"]=="roof_cover"].pivot(index="level", columns="model", values="relativity").fillna(1.0).to_csv(roof_cover_path)
    relativities[relativities["variable"]=="roof_shape"].pivot(index="level", columns="model", values="relativity").fillna(1.0).to_csv(roof_shape_path)

    with open(summary_path, "w") as f:
        f.write("=== Frequency Non-Cat (NB) ===\n")
        f.write(str(freq_nc.summary())+"\n\n")
        f.write("=== Frequency Named-Storm (Poisson + hazard offset) ===\n")
        f.write(str(freq_st.summary())+"\n\n")
        f.write("=== Severity Non-Cat (Gamma log) ===\n")
        f.write(str(sev_nc.summary())+"\n\n")
        f.write("=== Severity Named-Storm (Gamma log) ===\n")
        f.write(str(sev_st.summary())+"\n\n")

    print("\nWrote outputs to:", os.path.abspath(args.outdir))
    for p in [rels_path, pp_path, territory_path, fbc_path, roof_cover_path, roof_shape_path, summary_path]:
        print(" -", p)

if __name__ == "__main__":
    main()
