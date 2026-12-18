# Address Status Guide

The address verification assistant gives every address one of three statuses.

## VERIFIED
All five parts (house_number, street, area, city, phone) are present and the phone number is a valid Pakistani mobile number. The order can go to dispatch or to the COD confirmation message.

## INCOMPLETE
One or more parts are missing or invalid. The names of these parts are returned in the missing_fields list, using exactly these names: house_number, street, area, city, phone. The customer is asked only for the parts in the list. The order is not dispatched.

## NEEDS REVIEW
All five parts are present but the address looks inconsistent, for example the area does not belong to the city. A human agent reviews the address within 4 working hours. The customer is never cancelled automatically because of this status.

A new customer with no order history is not suspicious. The status depends only on the address, never on how long the customer has been with us.
