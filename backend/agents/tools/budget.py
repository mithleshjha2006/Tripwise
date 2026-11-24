from langchain_core.tools import tool
@tool
def calculate_trip_budget(Transport: int,Accommodation: int,Food: int,Local_transport:int ,Activities: int,Miscellaneous: int)->dict:
    """Budget Calculation by checking all conditions"""
    total = sum([Transport,Accommodation,Food,Local_transport,Activities,Miscellaneous])
    if any(cost<0 for cost in [Transport,Accommodation,Food,Local_transport,Activities,Miscellaneous]):
        return{
            "message":"Negative values not allowed"
        }
    return {
        "Transport" : Transport,
        "Accommodation":Accommodation,
        "Food":Food,
        "Local_transport":Local_transport,
        "Activities":Activities,
        "Miscellaneous":Miscellaneous,
        "Total":total
    } 