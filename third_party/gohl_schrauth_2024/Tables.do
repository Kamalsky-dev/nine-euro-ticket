*-------------------------------------------------------------------------------
*--- (0) Set globals
*-------------------------------------------------------------------------------
clear all


global pathdat "path/dta"
global pathgraph "path/graph"
global pathtab "path/tables"



*-------------------------------------------------------------------------------
*--- (1) Preparing data for estimation  
*-------------------------------------------------------------------------------
use "$pathdat/air_pollution.dta", clear

replace meanfuel=meanfuel*100
gen fuelinter= meanfuel*treatgroup*post

gen inter=0
replace inter= 1 if treatgroup==1 & post==1

*Only keep traffic stations
keep if typeofstation==3

*Only keep regular non-school holidays
drop if ferien==1

*---------------------------------------------------------------------------------------------------------------
*--- (2)  Absolute Values: The analysis corresponds to Table A.3 in the paper
*---------------------------------------------------------------------------------------------------------------

est clear 

local depvar "aqi"
foreach x in `depvar' { 

preserve
keep if month==5 | month==6 
eststo:  reghdfe `x' inter  i.year#c.meanfuel meanfuel feiertag windspeed temperature niederschlag rainsq tempsq windsq, absorb(i.year#i.bl i.dow i.month#i.bl i.statid) cluster(kreis)
estadd local  Co  "Yes"
estadd local  FE  "Yes"
estadd local  YE  "Yes"
estadd local  DOW  "Yes"
estadd local  Years  "18,19,22"
estadd local  Months  "May-June"

restore 


preserve
keep if month==5 | month==6 | month==7
eststo:  reghdfe `x' inter i.year#c.meanfuel meanfuel feiertag windspeed temperature niederschlag rainsq tempsq windsq ferien, absorb(i.year#i.bl i.month#i.bl i.dow i.statid) cluster(kreis)
estadd local  Co  "Yes"
estadd local  FE  "Yes"
estadd local  YE  "Yes"
estadd local  DOW  "Yes"
estadd local  Years  "18,19,22"
estadd local  Months  "May-July"

restore 

preserve
keep if month==5 | month==6 | month==7 | month==8 
eststo:  reghdfe `x' inter  i.year#c.meanfuel meanfuel feiertag windspeed temperature niederschlag rainsq tempsq windsq ferien, absorb(i.year#i.bl i.month#i.bl i.dow i.statid) cluster(kreis)
estadd local  Co  "Yes"
estadd local  FE  "Yes"
estadd local  YE  "Yes"
estadd local  DOW  "Yes"
estadd local  Years  "18,19,22"
estadd local  Months  "May-August"

restore 


preserve
keep if month==8 | month==9 
cap drop inter
gen inter=0
replace inter=1 if treatgroup==1 & month==9
eststo:  reghdfe `x' inter i.year#c.meanfuel meanfuel feiertag windspeed temperature niederschlag rainsq tempsq windsq ferien, absorb(i.year#i.bl i.month#i.bl i.dow i.statid) cluster(kreis)
estadd local  Co  "Yes"
estadd local  FE  "Yes"
estadd local  YE  "Yes"
estadd local  DOW  "Yes"
estadd local  Years  "18,19,22"
estadd local  Months  "August-Sep"

restore 


}
esttab using "$pathtab/main_day_absolute.tex", replace nomtitles ///
b(4) se(4) obslast ///
keep(inter) ///
coeflabel(inter "Interaction" ) ///
star(* 0.10 ** 0.05 *** 0.01) ///
label booktabs  collabels(none)   ///
scalars( "Co Covariates"  "DOW Day of Week FE" "YE Year FE" "FE Station FE" "k \hline" "Years Observed Years"  "Months Included Months" "N Observations") nonotes 

*-------------------------------------------------------------------------------
*--- (3)  Main Estimation: Table 1 in the paper
*-------------------------------------------------------------------------------

replace aqi=log(aqi)

est clear 

*Main Table
local depvar "aqi"
foreach x in `depvar' { 


preserve
keep if month==5 | month==6 
eststo:  reghdfe `x' inter i.year#c.meanfuel meanfuel feiertag windspeed temperature niederschlag rainsq tempsq windsq, absorb(i.year#i.bl i.month#i.bl i.dow i.statid) cluster(kreis)
estadd local  Co  "Yes"
estadd local  FE  "Yes"
estadd local  YE  "Yes"
estadd local  DOW  "Yes"
estadd local  Years  "18,19,22"
estadd local  Months  "May-June"


restore 


preserve
keep if month==5 | month==6 | month==7
eststo:  reghdfe `x' inter i.year#c.meanfuel meanfuel feiertag windspeed temperature niederschlag rainsq tempsq windsq, absorb(i.year#i.bl i.month#i.bl i.dow i.statid) cluster(kreis)
estadd local  Co  "Yes"
estadd local  FE  "Yes"
estadd local  YE  "Yes"
estadd local  DOW  "Yes"
estadd local  Years  "18,19,22"
estadd local  Months  "May-July"

restore 

preserve
keep if month==5 | month==6 | month==7 | month==8 
eststo:  reghdfe `x' inter i.year#c.meanfuel meanfuel feiertag windspeed temperature niederschlag rainsq tempsq windsq, absorb(i.year#i.bl i.month#i.bl i.dow i.statid) cluster(kreis)
estadd local  Co  "Yes"
estadd local  FE  "Yes"
estadd local  YE  "Yes"
estadd local  DOW  "Yes"
estadd local  Years  "18,19,22"
estadd local  Months  "May-August"

restore 

preserve
keep if month==5 | month==6

drop if year==2022
cap drop inter
gen inter=placebo*post
eststo:  reghdfe `x' feiertag windspeed temperature niederschlag rainsq tempsq windsq post inter i.year#c.meanfuel meanfuel, absorb(i.statid i.year#i.bl i.month#i.bl i.dow ) cluster(kreis)
estadd local  Co  "Yes"
estadd local  FE  "Yes"
estadd local  YE  "Yes"
estadd local  DOW  "Yes"
estadd local  Years  "18,19"
estadd local  Months  "May-June"

restore


preserve
keep if month==5 | month==6 | month==7 

drop if year==2022
cap drop inter
gen inter=placebo*post
eststo:  reghdfe `x' feiertag windspeed temperature niederschlag rainsq tempsq windsq post inter i.year#c.meanfuel meanfuel ferien , absorb(i.statid i.year#i.bl i.month#i.bl i.dow) cluster(kreis)
estadd local  Co  "Yes"
estadd local  FE  "Yes"
estadd local  YE  "Yes"
estadd local  DOW  "Yes"
estadd local  Years  "18,19"
estadd local  Months  "May-July"

restore


preserve
keep if month==5 | month==6 | month==7 | month==8

drop if year==2022
cap drop inter
gen inter=placebo*post
eststo:  reghdfe `x'  feiertag windspeed temperature niederschlag rainsq tempsq windsq post inter i.year#c.meanfuel meanfuel ferien , absorb(i.statid i.year#i.bl i.month#i.bl i.month i.dow i.month) cluster(kreis)
estadd local  Co  "Yes"
estadd local  FE  "Yes"
estadd local  YE  "Yes"
estadd local  DOW  "Yes"
estadd local  Years  "18,19"
estadd local  Months  "May-August"

restore


preserve
keep if month==8 | month==9 
cap drop inter
gen inter=0
replace inter=1 if treatgroup==1 & month==9
eststo:  reghdfe `x' inter i.year#c.meanfuel meanfuel feiertag windspeed temperature niederschlag rainsq tempsq windsq ferien , absorb(i.year#i.bl i.month#i.bl i.dow i.statid) cluster(kreis)
estadd local  Co  "Yes"
estadd local  FE  "Yes"
estadd local  YE  "Yes"
estadd local  DOW  "Yes"
estadd local  Years  "18,19,22"
estadd local  Months  "August-Sep"

restore 


}
esttab using "$pathtab/main_day.tex", replace nomtitles ///
b(4) se(4) obslast ///
keep(inter) ///
coeflabel(inter "Interaction" ) ///
star(* 0.10 ** 0.05 *** 0.01) ///
label booktabs  collabels(none)   ///
scalars( "Co Covariates"  "DOW Day of Week FE" "YE Year FE" "FE Station FE" "k \hline" "Years Observed Years"  "Months Included Months" "N Observations") nonotes 

*-------------------------------------------------------------------------------
*--- (4)  Berlin Estimation: Table A.1 in the paper
*-------------------------------------------------------------------------------

*-------------------------------------------------------------------------------
*--- (a) Air Pollution Data  
*-------------------------------------------------------------------------------*
use "$pathdat/air_pollution.dta", clear

replace meanfuel=meanfuel*100
gen fuelinter= meanfuel*treatgroup*post

gen inter=0
replace inter= 1 if treatgroup==1 & post==1

*Only keep traffic stations
keep if typeofstation==3

replace aqi=log(aqi)

*Due to low number of observations we here include school holidays but control for them
gen interferien=inter*ferien


*Berlin 

est clear
local depvar "aqi"
foreach x in `depvar' { 


preserve
keep if month==5 | month==6 
keep if bl==11
eststo:  reghdfe `x' inter i.year#c.meanfuel meanfuel feiertag windspeed temperature niederschlag rainsq tempsq windsq ferien interferien, absorb(i.year#i.bl i.month#i.bl i.dow i.statid) vce(robust)
estadd local  Co  "Yes"
estadd local  FE  "Yes"
estadd local  YE  "Yes"
estadd local  DOW  "Yes"
estadd local  Years  "18,19,22"
estadd local  Months  "May-June"


restore 



preserve
keep if month==5 | month==6 | month==7
keep if bl==11
eststo:  reghdfe `x' inter i.year#c.meanfuel meanfuel feiertag windspeed temperature niederschlag rainsq tempsq windsq ferien interferien, absorb(i.year#i.bl i.month#i.bl i.dow i.statid) vce(robust)
estadd local  Co  "Yes"
estadd local  FE  "Yes"
estadd local  YE  "Yes"
estadd local  DOW  "Yes"
estadd local  Years  "18,19,22"
estadd local  Months  "May-July"

restore 

preserve
keep if month==5 | month==6 | month==7 | month==8 
keep if bl==11
eststo:  reghdfe `x' inter i.year#c.meanfuel meanfuel feiertag windspeed temperature niederschlag rainsq tempsq windsq ferien interferien, absorb(i.year#i.bl i.month#i.bl i.dow i.statid) vce(robust)
estadd local  Co  "Yes"
estadd local  FE  "Yes"
estadd local  YE  "Yes"
estadd local  DOW  "Yes"
estadd local  Years  "18,19,22"
estadd local  Months  "May-August"

restore 


}
esttab using "$pathtab/Berlin_air.tex", replace nomtitles ///
b(4) se(4) obslast ///
keep(inter) ///
coeflabel(inter "Interaction" ) ///
star(* 0.10 ** 0.05 *** 0.01) ///
label booktabs  collabels(none)   ///
scalars( "Co Covariates"  "DOW Day of Week FE" "YE Year FE" "FE Station FE" "k \hline" "Years Observed Years"  "Months Included Months" "N Observations") nonotes 


*-------------------------------------------------------------------------------
*--- (b) Traffic Data  
*-------------------------------------------------------------------------------

use "$pathdat/traffic_berlin.dta", clear

drop if ferien==1

replace meanfuel=meanfuel*100
gen fuelinter= meanfuel*treat*post
drop if hour < 6
drop if hour > 20



est clear 


local depvar "lkfz_vol"
foreach x in `depvar' { 


preserve

keep if month==5 | month==6 
gen inter=0
replace inter= 1 if treatgroup==1 & post==1
eststo:  reghdfe `x' inter  i.year#c.meanfuel meanfuel feiertag windspeed temperature niederschlag rainsq tempsq windsq , absorb(i.dow i.statid i.month i.year) vce(robust)
estadd local  Co  "Yes"
estadd local  FE  "Yes"
estadd local  YE  "Yes"
estadd local  DOW  "Yes"
estadd local  Years  "18,19,22"
estadd local  Months  "May-June"
restore



preserve
keep if month==5 | month==6 | month == 7
gen inter=0
replace inter= 1 if treatgroup==1 & post==1
eststo:  reghdfe `x' inter  i.year#c.meanfuel meanfuel feiertag windspeed temperature niederschlag rainsq tempsq windsq , absorb(i.dow i.statid i.month i.year ) vce(robust)
estadd local  Co  "Yes"
estadd local  FE  "Yes"
estadd local  YE  "Yes"
estadd local  DOW  "Yes"
estadd local  Years  "18,19,22"
estadd local  Months  "May-July"


restore 

preserve
keep if month==5 | month==6 | month == 7 | month == 8
gen inter=0
replace inter= 1 if treatgroup==1 & post==1
eststo:  reghdfe `x' inter  i.year#c.meanfuel meanfuel feiertag windspeed temperature niederschlag rainsq tempsq windsq , absorb(i.dow i.statid i.month i.year ) vce(robust)
estadd local  Co  "Yes"
estadd local  FE  "Yes"
estadd local  YE  "Yes"
estadd local  DOW  "Yes"
estadd local  Years  "18,19,22"
estadd local  Months  "May-August"


restore 

}




esttab using "$pathtab/traffic_berlin.tex", replace nomtitles ///
b(4) se(4) obslast ///
keep(inter) ///
coeflabel(inter "Interaction" ) ///
star(* 0.10 ** 0.05 *** 0.01) ///
label booktabs  collabels(none)   ///
scalars( "Co Covariates"  "DOW Day of Week FE" "YE Year FE" "FE Station FE" "k \hline" "Years Observed Years"  "Months Included Months" "N Observations") nonotes 


/*Note: Table A.1 (berlin_outcomes.tex) combines the results from both tables generated above */

*-----------------------------------------------------------------------------------------
*---  5) Station specific day and year fixed effects, Table A.6 in Paper 
*-----------------------------------------------------------------------------------------
use "$pathdat/air_pollution.dta", clear

replace meanfuel=meanfuel*100
gen fuelinter= meanfuel*treatgroup*post

gen inter=0
replace inter= 1 if treatgroup==1 & post==1

*Only keep traffic stations
keep if typeofstation==3

*Only keep regular non-school holidays
drop if ferien==1

replace aqi=log(aqi)

est clear 
local depvar "aqi"
foreach x in `depvar' { 


preserve
keep if month==5 | month==6 
eststo:  reghdfe `x' inter i.year#c.meanfuel meanfuel feiertag windspeed temperature niederschlag rainsq tempsq windsq  ferien i.inter#ferien, absorb(i.year#i.statid i.month#i.statid  i.dow#i.statid i.statid) cluster(kreis)
estadd local  Co  "Yes"
estadd local  FE  "Yes"
estadd local  YE  "Yes"
estadd local  DOW  "Yes"
estadd local  Years  "18,19,22"
estadd local  Months  "May-June"


restore 


preserve
keep if month==5 | month==6 | month==7
eststo:  reghdfe `x' inter i.year#c.meanfuel meanfuel feiertag windspeed temperature niederschlag rainsq tempsq windsq ferien i.inter#ferien, absorb(i.year#i.statid i.month#i.statid i.dow#i.statid i.statid) cluster(kreis)
estadd local  Co  "Yes"
estadd local  FE  "Yes"
estadd local  YE  "Yes"
estadd local  DOW  "Yes"
estadd local  Years  "18,19,22"
estadd local  Months  "May-July"

restore 

preserve
keep if month==5 | month==6 | month==7 | month==8 
eststo:  reghdfe `x' inter i.year#c.meanfuel meanfuel feiertag windspeed temperature niederschlag rainsq tempsq windsq ferien i.inter#ferien, absorb(i.year#i.statid i.month#i.statid i.dow#i.statid i.statid) cluster(kreis)
estadd local  Co  "Yes"
estadd local  FE  "Yes"
estadd local  YE  "Yes"
estadd local  DOW  "Yes"
estadd local  Years  "18,19,22"
estadd local  Months  "May-August"

restore 
}

esttab using "$pathtab/statidinter.tex", replace nomtitles ///
b(4) se(4) obslast ///
keep(inter) ///
coeflabel(inter "Interaction" ) ///
star(* 0.10 ** 0.05 *** 0.01) ///
label booktabs  collabels(none)   ///
scalars( "Co Covariates"  "DOW Day of Week FE" "YE Year FE" "FE Station FE" "k \hline" "Years Observed Years"  "Months Included Months" "N Observations") nonotes


*-----------------------------------------------------------------------------------------
*--- (6) Clustering at station id, corresponds to Table A.4 in paper
*-----------------------------------------------------------------------------------------
*Reset as inter adjusted for placebo results
cap drop inter
gen inter=0
replace inter= 1 if treatgroup==1 & post==1

est clear
local depvar "aqi"

foreach x in `depvar' { 

preserve
keep if month==5 | month==6 
eststo:  reghdfe `x' inter i.year#c.meanfuel meanfuel feiertag windspeed temperature niederschlag rainsq tempsq windsq, absorb(i.year#i.bl i.month#i.bl i.dow i.statid) cluster(i.statid)
estadd local  Co  "Yes"
estadd local  FE  "Yes"
estadd local  YE  "Yes"
estadd local  DOW  "Yes"
estadd local  Years  "18,19,22"
estadd local  Months  "May-June"


restore 


preserve
keep if month==5 | month==6 | month==7
eststo:  reghdfe `x' inter i.year#c.meanfuel meanfuel feiertag windspeed temperature niederschlag rainsq tempsq windsq , absorb(i.year#i.bl i.month#i.bl i.dow i.statid) cluster(i.statid)
estadd local  Co  "Yes"
estadd local  FE  "Yes"
estadd local  YE  "Yes"
estadd local  DOW  "Yes"
estadd local  Years  "18,19,22"
estadd local  Months  "May-July"

restore 

preserve
keep if month==5 | month==6 | month==7 | month==8 
eststo:  reghdfe `x' inter i.year#c.meanfuel meanfuel feiertag windspeed temperature niederschlag rainsq tempsq windsq , absorb(i.year#i.bl i.month#i.bl i.dow i.statid) cluster(i.statid)
estadd local  Co  "Yes"
estadd local  FE  "Yes"
estadd local  YE  "Yes"
estadd local  DOW  "Yes"
estadd local  Years  "18,19,22"
estadd local  Months  "May-August"

restore 


preserve
keep if month==5 | month==6

drop if year==2022
cap drop inter
gen inter=placebo*post
eststo:  reghdfe `x' feiertag windspeed temperature niederschlag rainsq tempsq windsq post inter i.year#c.meanfuel meanfuel, absorb(i.statid i.year#i.bl i.month#i.bl i.dow ) cluster(i.statid)
estadd local  Co  "Yes"
estadd local  FE  "Yes"
estadd local  YE  "Yes"
estadd local  DOW  "Yes"
estadd local  Years  "18,19"
estadd local  Months  "May-June"

restore


preserve
keep if month==5 | month==6 | month==7 

drop if year==2022
cap drop inter
gen inter=placebo*post
eststo:  reghdfe `x' feiertag windspeed temperature niederschlag rainsq tempsq windsq post inter i.year#c.meanfuel meanfuel, absorb(i.statid i.year#i.bl i.month#i.bl i.dow) cluster(i.statid)
estadd local  Co  "Yes"
estadd local  FE  "Yes"
estadd local  YE  "Yes"
estadd local  DOW  "Yes"
estadd local  Years  "18,19"
estadd local  Months  "May-July"

restore


preserve
keep if month==5 | month==6 | month==7 | month==8

drop if year==2022
cap drop inter
gen inter=placebo*post
eststo:  reghdfe `x'  feiertag windspeed temperature niederschlag rainsq tempsq windsq post inter i.year#c.meanfuel meanfuel, absorb(i.statid i.year#i.bl i.month#i.bl i.month i.dow i.month) cluster(i.statid)
estadd local  Co  "Yes"
estadd local  FE  "Yes"
estadd local  YE  "Yes"
estadd local  DOW  "Yes"
estadd local  Years  "18,19"
estadd local  Months  "May-August"

restore


preserve
keep if month==8 | month==9 
cap drop inter
gen inter=0
replace inter=1 if year==2022 & month==9
eststo:  reghdfe `x' inter i.year#c.meanfuel meanfuel feiertag windspeed temperature niederschlag rainsq tempsq windsq , absorb(i.year#i.bl i.month#i.bl i.dow i.statid) cluster(i.statid)
estadd local  Co  "Yes"
estadd local  FE  "Yes"
estadd local  YE  "Yes"
estadd local  DOW  "Yes"
estadd local  Years  "18,19,22"
estadd local  Months  "August-Sep"

restore 

preserve
keep if month==8 | month==9 

drop if year==2022
cap drop inter
gen inter=0
replace inter=1 if year==2019 & month==8
 reghdfe `x' feiertag windspeed temperature niederschlag rainsq tempsq windsq inter i.year#c.meanfuel meanfuel, absorb(i.statid i.year#i.bl i.month#i.bl i.dow ) cluster(i.statid)

restore


cap drop inter
gen inter=treatgroup*post


}
esttab using "$pathtab/clusterstation.tex", replace nomtitles ///
b(4) se(4)  obslast ///
keep(inter) ///
coeflabel(inter "Interaction" ) ///
star(* 0.10 ** 0.05 *** 0.01) ///
label booktabs  collabels(none)   ///
scalars( "Co Covariates"  "DOW Day of Week FE" "YE Year FE" "FE Station FE" "k \hline" "Years Observed Years" "Months Included Months"  "N Observations") nonotes 
est clear 

*-----------------------------------------------------------------------------------------
*7) Clustering at station year id, corresponds to Table A.5 in paper
*-----------------------------------------------------------------------------------------

cap drop clusteryear
gen clusteryear=statid*year
cap drop inter
gen inter=0
replace inter= 1 if treatgroup==1 & post==1

est clear 
local depvar "aqi"
*keep if weekend==1
foreach x in `depvar' { 
preserve
keep if month==5 | month==6 
eststo:  reghdfe aqi inter i.year#c.meanfuel meanfuel feiertag windspeed temperature niederschlag rainsq tempsq windsq , absorb(i.year#i.bl i.month#i.bl i.dow i.statid) cluster(i.clusteryear)
estadd local  Co  "Yes"
estadd local  FE  "Yes"
estadd local  YE  "Yes"
estadd local  DOW  "Yes"
estadd local  Years  "18,19,22"
estadd local  Months  "May-June"


restore 


preserve
keep if month==5 | month==6 | month==7
eststo:  reghdfe `x' inter i.year#c.meanfuel meanfuel feiertag windspeed temperature niederschlag rainsq tempsq windsq , absorb(i.year#i.bl i.month#i.bl i.dow i.statid) cluster(i.clusteryear)
estadd local  Co  "Yes"
estadd local  FE  "Yes"
estadd local  YE  "Yes"
estadd local  DOW  "Yes"
estadd local  Years  "18,19,22"
estadd local  Months  "May-July"

restore 

preserve
keep if month==5 | month==6 | month==7 | month==8 
eststo:  reghdfe `x' inter i.year#c.meanfuel meanfuel feiertag windspeed temperature niederschlag rainsq tempsq windsq , absorb(i.year#i.bl i.month#i.bl i.dow i.statid) cluster(i.clusteryear)
estadd local  Co  "Yes"
estadd local  FE  "Yes"
estadd local  YE  "Yes"
estadd local  DOW  "Yes"
estadd local  Years  "18,19,22"
estadd local  Months  "May-August"

restore 


preserve
keep if month==5 | month==6

drop if year==2022
cap drop inter
gen inter=placebo*post
eststo:  reghdfe `x' feiertag windspeed temperature niederschlag rainsq tempsq windsq post inter i.year#c.meanfuel meanfuel, absorb(i.statid i.year#i.bl i.month#i.bl i.dow ) cluster(i.clusteryear)
estadd local  Co  "Yes"
estadd local  FE  "Yes"
estadd local  YE  "Yes"
estadd local  DOW  "Yes"
estadd local  Years  "18,19"
estadd local  Months  "May-June"

restore


preserve
keep if month==5 | month==6 | month==7 

drop if year==2022
cap drop inter
gen inter=placebo*post
eststo:  reghdfe `x' feiertag windspeed temperature niederschlag rainsq tempsq windsq post inter i.year#c.meanfuel meanfuel, absorb(i.statid i.year#i.bl i.month#i.bl i.dow) cluster(i.clusteryear)
estadd local  Co  "Yes"
estadd local  FE  "Yes"
estadd local  YE  "Yes"
estadd local  DOW  "Yes"
estadd local  Years  "18,19"
estadd local  Months  "May-July"

restore


preserve
keep if month==5 | month==6 | month==7 | month==8

drop if year==2022
cap drop inter
gen inter=placebo*post
eststo:  reghdfe `x'  feiertag windspeed temperature niederschlag rainsq tempsq windsq post inter i.year#c.meanfuel meanfuel, absorb(i.statid i.year#i.bl i.month#i.bl i.month i.dow i.month) cluster(i.clusteryear)
estadd local  Co  "Yes"
estadd local  FE  "Yes"
estadd local  YE  "Yes"
estadd local  DOW  "Yes"
estadd local  Years  "18,19"
estadd local  Months  "May-August"

restore


preserve
keep if month==8 | month==9 
cap drop inter
gen inter=0
replace inter=1 if year==2022 & month==9
eststo:  reghdfe `x' inter i.year#c.meanfuel meanfuel feiertag windspeed temperature niederschlag rainsq tempsq windsq , absorb(i.year#i.bl i.month#i.bl i.dow i.statid) cluster(i.clusteryear)
estadd local  Co  "Yes"
estadd local  FE  "Yes"
estadd local  YE  "Yes"
estadd local  DOW  "Yes"
estadd local  Years  "18,19,22"
estadd local  Months  "August-Sep"

restore 

preserve
keep if month==8 | month==9 

drop if year==2022
cap drop inter
gen inter=0
replace inter=1 if year==2019 & month==8
 reghdfe `x' feiertag windspeed temperature niederschlag rainsq tempsq windsq inter i.year#c.meanfuel meanfuel, absorb(i.statid i.year#i.bl i.month#i.bl i.dow ) cluster(i.clusteryear)

restore


cap drop inter
gen inter=treatgroup*post


}
esttab using "$pathtab/clusterstationyear.tex", replace nomtitles ///
b(4) se(4)  obslast ///
keep(inter) ///
coeflabel(inter "Interaction" ) ///
star(* 0.10 ** 0.05 *** 0.01) ///
label booktabs  collabels(none)   ///
scalars( "Co Covariates"  "DOW Day of Week FE" "YE Year FE" "FE Station FE" "k \hline" "Years Observed Years" "Months Included Months"  "N Observations") nonotes 



/* From now on just with month May and June */

keep if month==5 | month==6


*-------------------------------------------------------------------------------
*--- (8) Heterogeneity: Table 2 in paper
*-------------------------------------------------------------------------------
est clear

sum kr_shfahrl, de
cap drop high_trans
gen high_trans=0
replace high_trans=1 if kr_shfahrl>r(p75)
set level 99


local hetero "fua_core fua high_trans weekend"
local depvar "aqi"
*keep if weekend==1
foreach x in `hetero' {

preserve 
keep if `x'==1
eststo:  reghdfe aqi inter ferien weekend feiertag windspeed temperature niederschlag rainsq tempsq windsq post i.year#c.meanfuel meanfuel, absorb(i.statid i.year#i.bl i.month#i.bl i.dow) cluster(kreis)
estadd local  Co  "Yes"
estadd local  FE  "Yes"
estadd local  YE  "Yes"
estadd local  DOW  "Yes"
restore

preserve 
keep if `x'==0

eststo: reghdfe aqi inter ferien weekend feiertag windspeed temperature niederschlag rainsq tempsq windsq post i.year#c.meanfuel meanfuel, absorb(i.statid i.year#i.bl i.month#i.bl i.dow) cluster(kreis)
estadd local  Co  "Yes"
estadd local  FE  "Yes"
estadd local  YE  "Yes"
estadd local  DOW  "Yes"
restore

}


use "$pathdat/air_pollution.dta", clear
keep if ferien==0
keep if month==5 | month==6
drop if year==2021
drop if year==2020
drop if year==2017

replace meanfuel=meanfuel*100
gen fuelinter= meanfuel*treatgroup*post
*drop if day<8 & month==6 & year==2022
*drop if day>24 & month==5 & year==2022
gen inter=0
replace inter= 1 if treatgroup==1 & post==1
keep if typeofstation==1
replace aqiback=log(aqiback)

local depvar "aqiback"
*keep if weekend==1
foreach x in `depvar' {
eststo:  reghdfe `x' ferien weekend feiertag windspeed temperature niederschlag rainsq tempsq windsq post inter i.year#c.meanfuel meanfuel, absorb(i.statid i.year#i.bl i.month#i.bl i.dow) cluster(kreis)
estadd local  Co  "Yes"
estadd local  FE  "Yes"
estadd local  YE  "Yes"
estadd local  DOW  "Yes"

}

esttab using "$pathtab/heterogeneity.tex", replace mtitle("Core FUA" "Non Core" "FUA" "Non FUA" "High PT" "Low PT" "Weekend" "Weekday" "Background St.")  ///
b(4) se(4) obslast ///
keep(inter) ///
coeflabel(inter "Interaction" ) ///
star(* 0.10 ** 0.05 *** 0.01) ///
label booktabs  collabels(none) compress  ///
scalars( "Co Covariates"  "DOW Day of Week FE" "YE Year FE" "FE Station FE" "k \hline"  "N Observations") nonotes 


*-------------------------------------------------------------------------------
*--- (9) Heterogeneity with interaction term: Table A.2 in Paper
*-------------------------------------------------------------------------------
use "$pathdat/air_pollution.dta", clear
keep if month==5 | month==6
replace meanfuel=meanfuel*100
gen fuelinter= meanfuel*treatgroup*post

gen inter=0
replace inter= 1 if treatgroup==1 & post==1

*Only keep traffic stations
keep if typeofstation==3

*Only keep regular non-school holidays
drop if ferien==1

replace aqi=log(aqi)

est clear

sum kr_shfahrl, de
cap drop high_trans
gen high_trans=0
replace high_trans=1 if kr_shfahrl>r(p75)


local hetero "fua_core fua high_trans weekend"
local depvar "aqi"
foreach x in `hetero' {

preserve 

gen interhetero`x'=`x'*inter
eststo:  reghdfe aqi inter interhetero`x' `x' weekend feiertag windspeed temperature niederschlag rainsq tempsq windsq post i.year#c.meanfuel meanfuel, absorb(i.statid i.year#i.bl i.month#i.bl i.dow) cluster(kreis)
estadd local  Co  "Yes"
estadd local  FE  "Yes"
estadd local  YE  "Yes"
estadd local  DOW  "Yes"
restore


}


use "$pathdat/air_pollution.dta", clear
keep if ferien==0
keep if month==5 | month==6
drop if year==2021
drop if year==2020
drop if year==2017
*ssc install eventdd
*ssc install reghdfe
*ssc install ftools

replace meanfuel=meanfuel*100
gen fuelinter= meanfuel*treatgroup*post
*drop if day<8 & month==6 & year==2022
*drop if day>24 & month==5 & year==2022
gen inter=0
replace inter= 1 if treatgroup==1 & post==1
gen background=0
replace background=1 if typeofstation==1
replace aqi=log(aqi)
replace aqi=log(aqiback) if typeofstation==1

local hetero "background"
*keep if weekend==1
foreach x in `hetero' {
gen interhetero`x'=`x'*inter
sum interhetero`x'
eststo:  reghdfe aqi inter interhetero`x' `x' weekend feiertag windspeed temperature niederschlag rainsq tempsq windsq post i.year#c.meanfuel meanfuel, absorb(i.statid i.year#i.bl i.month#i.bl i.dow) cluster(kreis)
estadd local  Co  "Yes"
estadd local  FE  "Yes"
estadd local  YE  "Yes"
estadd local  DOW  "Yes"

}

esttab using "$pathtab/heterogeneity_inter.tex", replace mtitle("Core FUA" "FUA""High PT" "Low PT" "Weekend"  "Background St.")  ///
b(4) se(4) obslast ///
keep(inter interheterofua_core interheterofua interheterohigh_trans interheteroweekend interheterobackground) ///
coeflabel(inter "Interaction" ) ///
star(* 0.10 ** 0.05 *** 0.01) ///
label booktabs  collabels(none) compress  ///
scalars( "Co Covariates"  "DOW Day of Week FE" "YE Year FE" "FE Station FE" "k \hline"  "N Observations") nonotes 


*-------------------------------------------------------------------------------
*--- (10) Individual pollutants: Table A.8
*-------------------------------------------------------------------------------

use "$pathdat/air_pollution.dta", clear
keep if month==5 | month==6
drop if ferien==1

drop if year==2021
drop if year==2020
drop if year==2017
est clear 

replace meanfuel=meanfuel*100
gen fuelinter= meanfuel*treatgroup*post
*drop if day<8 & month==6 & year==2022
*drop if day>24 & month==5 & year==2022
gen inter=0
replace inter= 1 if treatgroup==1 & post==1
keep if typeofstation==3

est clear 
local depvar "lnpm10day lnpm25day lnno2day pm10day pm25day no2day"
*keep if weekend==1
foreach x in `depvar' {
eststo:  reghdfe `x' ferien weekend feiertag windspeed temperature niederschlag rainsq tempsq windsq post inter i.year#c.meanfuel meanfuel, absorb(i.statid i.year#i.bl i.month#i.bl i.dow) cluster(kreis)
estadd local  Co  "Yes"
estadd local  FE  "Yes"
estadd local  YE  "Yes"
estadd local  DOW  "Yes"

}
esttab using "$pathtab/main_pollutant.tex", replace mtitle("log(\pmm)" "log(\pmmm)" "log(\no)"  "\pmm" "\pmmm" "\no" )  ///
b(4) se(4) ///
keep(inter) ///
coeflabel(inter "Interaction" ) ///
star(* 0.10 ** 0.05 *** 0.01) ///
label booktabs  collabels(none) compress  ///
scalars( "Co Covariates"  "DOW Day of Week FE" "YE Year FE" "FE Station FE" "k \hline"  "N Observations") nonotes 




*-------------------------------------------------------------------------------
*--- (11) Leave one out: Days Table A.8
*-------------------------------------------------------------------------------

use "$pathdat/air_pollution.dta", clear
keep if month==5 | month==6
drop if ferien==1
drop if year==2021
drop if year==2020
drop if year==2017

est clear 


replace meanfuel=meanfuel*100
gen fuelinter= meanfuel*treatgroup*post
*drop if day<8 & month==6 & year==2022
*drop if day>24 & month==5 & year==2022
gen inter=0
replace inter= 1 if treatgroup==1 & post==1
keep if typeofstation==3
replace aqi=log(aqi)

forvalues i = 0(1)2 {

drop if day>31-`i' & month==5 & year==2022
drop if day<=`i' & month==6 & year==2022

preserve 
local depvar "aqi"

foreach x in `depvar' {

eststo:  reghdfe `x' ferien weekend feiertag windspeed temperature niederschlag rainsq tempsq windsq post inter i.year#c.meanfuel meanfuel, absorb(i.statid i.year#i.bl i.month#i.bl i.dow) cluster(kreis)
estadd local  Co  "Yes"
estadd local  FE  "Yes"
estadd local  YE  "Yes"
estadd local  DOW  "Yes"

}
esttab using "$pathtab/dropobs.tex", replace  nomtitles  ///
b(4) se(4) obslast ///
keep(inter) ///
coeflabel(inter "Interaction" ) ///
star(* 0.10 ** 0.05 *** 0.01) ///
label booktabs  collabels(none) compress  ///
scalars( "Co Covariates"  "YE Year FE" "FE Station FE" "DOW Day of Week FE" "k \hline" "N Obs." ) nonotes
restore

}
