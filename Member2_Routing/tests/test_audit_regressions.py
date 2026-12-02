"""Targeted regressions discovered during the non-benchmark audit."""
import math
import pytest
from voyage_planner import VoyagePlanner
from voyage_planner.geo import haversine_nm, standard_geojson

@pytest.fixture(scope='module')
def planner(): return VoyagePlanner()

@pytest.mark.parametrize('point',[(0,-90),(0,90),(180,90),(179.9,65),(-179.9,65),(180,0),(-180,0)])
def test_spherical_nearest(planner,point):
    g=planner.backend._network(); node=planner.backend._snap(point)
    assert haversine_nm(point,node) <= min(haversine_nm(point,n) for n in g)+1e-6

def test_equivalent_longitudes_and_poles(planner):
    for a,b in [((180,0),(-180,0)),((0,90),(180,90)),((0,-90),(100,-90))]:
        assert planner.backend._snap(a)==planner.backend._snap(b)

def test_discontinuous_voyage_rejected(planner):
    response=planner.handle_voyage({'legs':[{'origin_port_id':'SGSIN','destination_port_id':'HKHKG'},{'origin_port_id':'NLRTM','destination_port_id':'DEHAM'}]})
    assert response['error_code']=='INVALID_REQUEST' and 'Leg 2' in response['message']

@pytest.mark.parametrize('value',[False,0,{},'bad',[],['SGSIN']*100])
def test_waypoint_validation(planner,value):
    r=planner.handle_route({'origin_port_id':'SGSIN','destination_port_id':'HKHKG','waypoints':value})
    assert r['status']==('success' if value==[] else 'error')

def test_huge_integer(planner):
    r=planner.handle_route({'origin_coordinates':{'latitude':10**1000,'longitude':0},'destination_port_id':'SGSIN'})
    assert r['error_code']=='INVALID_COORDINATES'

def test_nested_version_and_comparison_name(planner):
    r=planner.handle_voyage({'legs':[{'origin_port_id':'SGSIN','destination_port_id':'HKHKG','calculation_version':'bad'}]})
    assert r['error_code']=='INVALID_REQUEST'
    r=planner.handle_compare({'origin_port_id':'SGSIN','destination_port_id':'HKHKG','options':[{'route_name':False},{}]})
    assert r['error_code']=='INVALID_REQUEST'

@pytest.mark.parametrize('coords',[[[170,20],[190,30]], [[-170,20],[-190,30]], [[179,20],[180,22],[180,22],[181,24]], [[180,20],[181,22]], [[180,20],[179,22]], [[10,20],[10,20]]])
def test_standard_geojson_length(coords):
    result=standard_geojson(coords); lines=[result['coordinates']] if result['type']=='LineString' else result['coordinates']
    assert all(len(line)>=2 and all(-180<=lon<=180 and -90<=lat<=90 for lon,lat in line) for line in lines)
    assert all(abs(a[0]-b[0])<=180 for line in lines for a,b in zip(line,line[1:]))
    length=lambda p:sum(haversine_nm(a,b) for a,b in zip(p,p[1:]))
    assert math.isclose(sum(map(length,lines)),length(coords),abs_tol=1e-6)

def test_real_dateline_route(planner):
    r=planner.port_to_port('HKHKG','USHOU'); g=r['route_geometry_geojson']; assert g['type']=='MultiLineString'
    assert all(-180<=lon<=180 for line in g['coordinates'] for lon,lat in line)

def test_required_walk_warns(planner):
    r=planner.port_to_port('EGPSD','EGPSD',required_passage='SUEZ')
    assert any('revisits network nodes' in w for w in r['warnings'])
