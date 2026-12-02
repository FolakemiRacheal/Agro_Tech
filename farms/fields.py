from django.contrib.gis.geos import GEOSGeometry, Point
from django.contrib.gis.geos.error import GEOSException
from rest_framework import serializers


class GeoJSONPointField(serializers.Field):
    def to_internal_value(self, value):
        if isinstance(value, dict):
            coordinates = value.get("coordinates")
            if (
                value.get("type") != "Point"
                or not isinstance(coordinates, (list, tuple))
                or len(coordinates) != 2
            ):
                raise serializers.ValidationError("Provide a GeoJSON Point with longitude and latitude.")
            try:
                longitude, latitude = map(float, coordinates)
                point = Point(longitude, latitude, srid=4326)
            except (TypeError, ValueError):
                raise serializers.ValidationError("Point coordinates must be numbers.") from None
        elif isinstance(value, str):
            try:
                point = GEOSGeometry(value)
            except (GEOSException, TypeError, ValueError):
                raise serializers.ValidationError("Provide a valid WKT or GeoJSON Point.") from None
            if not isinstance(point, Point):
                raise serializers.ValidationError("Location must be a Point geometry.")
            if point.srid is None:
                point.srid = 4326
            elif point.srid != 4326:
                point.transform(4326)
        else:
            raise serializers.ValidationError("Provide a GeoJSON Point or WKT string.")

        if point.empty:
            raise serializers.ValidationError("Point coordinates cannot be empty.")
        if not -180 <= point.x <= 180 or not -90 <= point.y <= 90:
            raise serializers.ValidationError("Point coordinates are outside valid longitude/latitude ranges.")
        return point

    def to_representation(self, value):
        if value is None:
            return None
        return {"type": "Point", "coordinates": [value.x, value.y]}
