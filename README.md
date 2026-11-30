# Capstone

# Documentation Website: 
https://sites.google.com/willamette.edu/capstone-documentation-site/home?authuser=0 

## To Run 

### Star Map
To run the star map portion of this project navigate to the ``app.py`` file in the ``starmap frontend`` folder and run that. Then go to ``http://127.0.0.1:5000`` to see the map in action! In order to see the map you must enter coordinates and a time of interest. There will be a constellation toggle on the side to toggle visible constellations. At the bottom of the screen you can see a list of the 15 brightest stars in the sky if you chose to click on the 'visible stars' toggle. This feature ill likely change alot (or be removed) but for now it is implemented. 

__Star Map Requirements__ 
Flask
pandas
numpy
astropy

### Calendar - NOT WORKING (well) OR FULLY IMPLEMENTED
The calendar portion of this app is still deeply under development and thus does not have as neat of a little folder like hat map does. Flask is also not yet implemented on this portion of the project, as that was a directory that I did not figure out until more recently. In order to create the csv that is needed to see the calendar function, first run the python file ``Calendar.py``. My USNO api has been having some connectivity issues and thus the other APIS have not yet been connected until I figure the first one out. Thus, several data points are currently hard coded for testing purposes. Running ``Calendar.py`` will create a csv called ``Celestial_events[years].csv``. This csv can then me uploaded to ``Celestial_Calendar.html`` to see all of the events. In the future this should show expected meteor showers, lunar eclipses, major moon phases, solar eclipses, as well as both aphelions and perihelions. It is just not quite there yet. My goals for winter break is to get this function working as well as the star map function does. 

__Calendar Requirements__
datetime
pathlib
typing
zoneinfo
requests
timezonefinder
(Soon Flask) 

