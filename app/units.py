import math
from enum import Enum, auto

class UnitFormat(Enum):
    DECIMAL = auto()
    ARCHITECTURAL = auto()   # 1'-6 1/2"
    ENGINEERING = auto()     # 1'-6.500"
    FRACTIONAL = auto()      # 18 1/2
    SCIENTIFIC = auto()      # 1.55E+01

class AngleFormat(Enum):
    DECIMAL_DEGREES = auto()
    DEG_MIN_SEC = auto()
    GRADS = auto()
    RADIANS = auto()
    SURVEYOR = auto()

class UnitEngine:
    @staticmethod
    def format_length(value, format=UnitFormat.DECIMAL, precision=2, unit="mm"):
        """
        Formats a numeric length based on the specified format and precision.
        """
        if format == UnitFormat.SCIENTIFIC:
            return f"{value:.{precision}e} {unit}"
            
        if format == UnitFormat.ARCHITECTURAL or format == UnitFormat.ENGINEERING:
            # Assumes world units are inches for these formats
            # If unit is mm, we convert to inches first for display? 
            # Usually CAD works in "Units". Let's assume 1 unit = 1 inch for Arch/Eng.
            total_inches = value
            feet = int(total_inches // 12)
            inches = total_inches % 12
            
            if format == UnitFormat.ENGINEERING:
                return f"{feet}'-{inches:.{precision}f}\""
            else:
                # Architectural: feet'-inches fraction"
                whole_inches = int(inches)
                frac_inches = inches - whole_inches
                
                denom = 2**precision # precision 4 -> 1/16, precision 3 -> 1/8
                num = round(frac_inches * denom)
                
                if num == denom:
                    whole_inches += 1
                    num = 0
                if num == 0:
                    return f"{feet}'-{whole_inches}\""
                
                # Simplify fraction
                def gcd(a, b):
                    while b: a, b = b, a % b
                    return a
                
                common = gcd(num, denom)
                return f"{feet}'-{whole_inches} {num//common}/{denom//common}\""

        if format == UnitFormat.FRACTIONAL:
            whole = int(value)
            frac = value - whole
            denom = 2**precision
            num = round(frac * denom)
            
            if num == denom:
                whole += 1
                num = 0
            if num == 0:
                return f"{whole} {unit}"
            
            def gcd(a, b):
                while b: a, b = b, a % b
                return a
            common = gcd(num, denom)
            return f"{whole} {num//common}/{denom//common} {unit}"

        # Default Decimal
        return f"{value:.{precision}f} {unit}"

    @staticmethod
    def format_angle(value, format=AngleFormat.DECIMAL_DEGREES, precision=2):
        """
        Formats a numeric angle in degrees.
        """
        if format == AngleFormat.RADIANS:
            return f"{math.radians(value):.{precision}f}r"
        if format == AngleFormat.GRADS:
            return f"{(value * 400 / 360):.{precision}f}g"
        if format == AngleFormat.DEG_MIN_SEC:
            deg = int(value)
            min_float = (value - deg) * 60
            minutes = int(min_float)
            seconds = (min_float - minutes) * 60
            return f"{deg}°{minutes}'{seconds:.{precision}f}\""
            
        return f"{value:.{precision}f}°"
