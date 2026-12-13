*-------------------------------------------------------------------------------
*--- (0) Set globals
*-------------------------------------------------------------------------------

clear all


global pathdat "path\dta"
global pathgraph "path\graph"
global pathtab "path\tables"





*-------------------------------------------------------------------------------
*--- (1) Preparing data for estimation  
*-------------------------------------------------------------------------------
use "$pathdat/traffic_berlin.dta", clear

drop if ferien==1

*| month==7 | month==8
*drop if year==2017
*ssc install eventdd
*ssc install reghdfe
*ssc install ftools
replace meanfuel=meanfuel*100
gen fuelinter= meanfuel*treat*post
*drop if day<8 & month==6 & year==2022
*drop if day>24 & month==5 & year==2022

*keep if ferien==0



*-------------------------------------------------------------------------------
*--- (1)  Main Estimation
*-------------------------------------------------------------------------------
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

/*
local depvar "lkfz_vol"
foreach x in `depvar' { 
preserve
keep if month==5 | month==6

drop if year==2022
gen placebo = 0
replace placebo = 1 if year == 2019
cap drop inter
gen inter=placebo*post
eststo:  reghdfe `x' inter i.year#c.meanfuel meanfuel feiertag windspeed temperature niederschlag rainsq tempsq windsq ferien, absorb(i.dow i.statid ) vce(robust)
estadd local  Co  "Yes"
estadd local  FE  "Yes"
estadd local  YE  "Yes"
estadd local  DOW  "Yes"
estadd local  Years  "18,19"
estadd local  Months  "May-June"

restore
}

*/

esttab using "$pathtab/traffic_berlin.tex", replace nomtitles ///
b(4) se(4) obslast ///
keep(inter) ///
coeflabel(inter "Interaction" ) ///
star(* 0.10 ** 0.05 *** 0.01) ///
label booktabs  collabels(none)   ///
scalars( "Co Covariates"  "DOW Day of Week FE" "YE Year FE" "FE Station FE" "k \hline" "Years Observed Years"  "Months Included Months" "N Observations") nonotes 




*-------------------------------------------------------------------------------
*--- (2) Balanced panel
*-------------------------------------------------------------------------------
use "$pathdat/traffic_berlin.dta", clear

drop if ferien==1


replace meanfuel=meanfuel*100
gen fuelinter= meanfuel*treat*post


drop if hour < 6
drop if hour > 20

* Generate a variable that identifies whether a station is in the panel in 2022
gen year22 = 1 if year == 2022
bysort statid (year22) : replace year22 = year22[_n-1] if missing(year22)
drop if year22 == .

gen year19 = 1 if year == 2019
bysort statid (year19) : replace year19 = year19[_n-1] if missing(year19)
drop if year19 == .

gen year18 = 1 if year == 2019
bysort statid (year18) : replace year18 = year18[_n-1] if missing(year18)
drop if year18 == .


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



esttab using "$pathtab/traffic_berlin_balanced.tex", replace nomtitles ///
b(4) se(4) obslast ///
keep(inter) ///
coeflabel(inter "Interaction" ) ///
star(* 0.10 ** 0.05 *** 0.01) ///
label booktabs  collabels(none)   ///
scalars( "Co Covariates"  "DOW Day of Week FE" "YE Year FE" "FE Station FE" "k \hline" "Years Observed Years"  "Months Included Months" "N Observations") nonotes 

*-------------------------------------------------------------------------------
*--- (3)  Main Visual Support (absolute volume )
*------------------------------------------------------------------------------- 
use "$pathdat/traffic_berlin.dta", clear

preserve
cap drop help
gen help=dow+7 if year==2022
replace help=dow if year<2022
drop if feiertag==1
drop if ferien==1
drop if hour < 6
drop if hour > 20
keep if month == 5 | month == 6 
local depvar "lkfz_vol"
foreach x in `depvar' {
sa "$pathdat/intermediate_traffic.dta", replace

statsby, by(help treat month) : ci means lkfz_vol, level(99) 
twoway rcap lb ub help if treat==0 & month==5, title("vs") lpattern(solid dash) lc(black grey)  lc(blue) xline(6.5)|| ///
connected mean help if treat==0 & month==5 , lc(grey) lpattern(dot) mc(blue) || rcap lb ub help if treat==0 & month==6, lc(red) || ///
 connected mean help if treat==0 & month==6, lc(grey) lpattern(dot) mc(red) xlabel(0(1)13) || rcap lb ub help if treat==1 & month==5, lc(blue) || ///
 connected mean help if treat==1 & month==5 , lc(grey) lpattern(dot) mc(blue) || rcap lb ub help if treat==1 & month==6, lc(red) || ///
 connected mean help if treat==1 & month==6, lc(grey) lpattern(dot) mc(red) xlabel(0 "Sun" 1 "Mon" 2 "Tues" 3 "Wed" 4 "Thur" 5 "Fri" 6 ////
 "Sat" 7 "Sun" 8 "Mon" 9 "Tues" 10 "Wed" 11 "Thur" 12 "Fri" 13 "Sat", angle(vertical)) ///
 legend(order(1 "May" 3 "June")) xtitle("Days of the Week") ytitle("log(vehicle volume)") text( 6.72 2 "2018/2019", place(se) s(4) just(left) margin(l+5 t+1 b+1) width(20)) ///
text( 6.72 9 "2022", place(se) s(4) just(left) margin(l+5 t+1 b+2) width(20) )

graph export "$pathgraph/traffic_graph_log.pdf", replace
}
restore


use "$pathdat/traffic_berlin.dta", clear

preserve
cap drop help
gen help=dow+7 if year==2022
replace help=dow if year<2022
drop if feiertag==1
drop if ferien==1
drop if hour < 6
drop if hour > 20
keep if month == 5 | month == 6
local depvar "kfz_vol"
foreach x in `depvar' {
sa "$pathdat/intermediate_traffic.dta", replace

statsby, by(help treat month) : ci means kfz_vol, level(99) 
twoway rcap lb ub help if treat==0 & month==5, title("vs") lpattern(solid dash) lc(black grey)  lc(blue) xline(6.5)|| ///
connected mean help if treat==0 & month==5 , lc(grey) lpattern(dot) mc(blue) || rcap lb ub help if treat==0 & month==6, lc(red) || ///
 connected mean help if treat==0 & month==6, lc(grey) lpattern(dot) mc(red) xlabel(0(1)13) || rcap lb ub help if treat==1 & month==5, lc(blue) || ///
 connected mean help if treat==1 & month==5 , lc(grey) lpattern(dot) mc(blue) || rcap lb ub help if treat==1 & month==6, lc(red) || ///
 connected mean help if treat==1 & month==6, lc(grey) lpattern(dot) mc(red) xlabel(0 "Sun" 1 "Mon" 2 "Tues" 3 "Wed" 4 "Thur" 5 "Fri" 6 ////
 "Sat" 7 "Sun" 8 "Mon" 9 "Tues" 10 "Wed" 11 "Thur" 12 "Fri" 13 "Sat", angle(vertical)) ///
 legend(order(1 "May" 3 "June")) xtitle("Days of the Week") ytitle("Vehicle volume") text( 6.3 2 "2018/2019", place(se) s(4) just(left) margin(l+5 t+1 b+1) width(20)) ///
text( 6.3 9 "2022", place(se) s(4) just(left) margin(l+5 t+1 b+2) width(20) )

graph export "$pathgraph/traffic_graph.pdf", replace
}
restore



*-------------------------------------------------------------------------------
*--- () LKW and PKW travel differentiated  
*-------------------------------------------------------------------------------
use "$pathdat/traffic_berlin.dta", clear

drop if ferien==1


replace meanfuel=meanfuel*100
gen fuelinter= meanfuel*treat*post

drop if hour < 6
drop if hour > 20



est clear 


local depvar " lkw_vol"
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


esttab using "$pathtab/traffic_berlin_pkwlkw.tex", replace nomtitles ///
b(4) se(4) obslast ///
keep(inter) ///
coeflabel(inter "Interaction" ) ///
star(* 0.10 ** 0.05 *** 0.01) ///
label booktabs  collabels(none)   ///
scalars( "Co Covariates"  "DOW Day of Week FE" "YE Year FE" "FE Station FE" "k \hline" "Years Observed Years"  "Months Included Months" "N Observations") nonotes 

