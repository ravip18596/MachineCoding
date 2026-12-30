package ravi.LLD;

// Core Entities -> Rider, Driver, Location, Trip, PaymentReceipt
// Strategy DP -> FareStrategy, PayStrategy
// Facade DP -> TripService
// Enums -> PaymentStatus, VehicleType, RideStatus

import java.util.HashMap;
import java.util.Map;
import java.util.UUID;

enum PaymentStatus {
    SUCCESS, FAILURE;
}

enum VehicleType {
    TWO_WHEELER, THREE_WHEELER, FOUR_WHEELER;
}

enum RideStatus {
    REQUESTED, IN_PROGRESS, COMPLETED;
}

class Rider{
    private final int id;
    private final String name;

    public Rider(int id, String name){
        this.id = id;
        this.name = name;
    }
}

class Driver{
    private final int id;
    private final String name;
    private final VehicleType vehicleType;
    private final String vehicleNo;

    public Driver(int id, String name, VehicleType vehicleType, String vehicleNo){
        this.id = id;
        this.name = name;
        this.vehicleType = vehicleType;
        this.vehicleNo = vehicleNo;
    }

    public VehicleType getVehicleType() {
        return vehicleType;
    }

}

class Location {
    private final String id;
    private final int distance;

    public Location(int distance){
        this.id = UUID.randomUUID().toString();
        this.distance = distance;
    }

    public int getDistance() {
        return this.distance;
    }
}

class Trip {
    protected final String id;
    protected final Rider rider;
    protected final Driver driver;
    protected final Location src, dest;
    private RideStatus rideStatus;

    public Trip(Rider rider, Driver driver, Location src, Location dest){
        this.id = UUID.randomUUID().toString();
        this.rider = rider;
        this.driver = driver;
        this.src = src;
        this.dest = dest;
        this.rideStatus = null;
    }

     public void setRideStatus(RideStatus status){
        rideStatus = status;
     }

    public RideStatus getRideStatus() {
        return rideStatus;
    }
}

class PaymentReceipt{
    private final String id;
    public final PaymentStatus paymentStatus;
    public final double amount;

    public PaymentReceipt(double amount){
        this.id = UUID.randomUUID().toString();
        this.paymentStatus = PaymentStatus.SUCCESS;
        this.amount = amount;
    }
}

interface FareStrategy{
    Double calculateFare(Trip trip, Map<VehicleType, Double> rateCard);
}

class BaseFareStrategy implements FareStrategy{
    public Double calculateFare(Trip trip, Map<VehicleType, Double> rateCard){
        System.out.println("[BaseFare] Calculating fare for trip id:" + trip.id);
        int distance = Math.abs(trip.src.getDistance() - trip.dest.getDistance());
        Double rate = rateCard.get(trip.driver.getVehicleType());
        Double fare = distance * rate;
        System.out.println("[BaseFare] Calculated fare for trip id:" + trip.id + " is: "+ fare);
        return fare;
    }
}

class DynamicFareStrategy implements FareStrategy{
    private final Double baseFareMultiplier;

    public DynamicFareStrategy(){
        this.baseFareMultiplier = 1.5;
    }

    public Double calculateFare(Trip trip, Map<VehicleType, Double> rateCard){
        System.out.println("[DynamicFare] Calculating fare for trip id:" + trip.id);
        int distance = Math.abs(trip.src.getDistance() - trip.dest.getDistance());
        Double rate = rateCard.get(trip.driver.getVehicleType());
        Double fare = distance * rate * this.baseFareMultiplier;
        System.out.println("[DynamicFare] Calculated fare for trip id:" + trip.id + " is: "+ fare);
        return fare;
    }
}

interface PayStrategy{
    PaymentReceipt pay(double amount);
}

class UPIPayStrategy implements PayStrategy{
    public PaymentReceipt pay(double amount) {
        PaymentReceipt receipt = new PaymentReceipt(amount);
        System.out.println("[PG] Payment successful of amount:"+amount);
        return receipt;
    }
}

class TripService {
    private final Trip trip;
    private final FareStrategy fareStrategy;
    private final PayStrategy payStrategy;
    private final Map<VehicleType, Double> vehicleRateCard;

    public TripService(Trip trip, FareStrategy fareStrategy, PayStrategy payStrategy){
        this.trip = trip;
        this.fareStrategy = fareStrategy;
        this.payStrategy = payStrategy;
        this.vehicleRateCard = new HashMap<>(Map.of(
                VehicleType.TWO_WHEELER, 20.0,
                VehicleType.THREE_WHEELER, 30.0,
                VehicleType.FOUR_WHEELER, 50.0
        ));
    }

    public void ride_requested(){
        if (trip.getRideStatus() != null){
            throw new IllegalArgumentException("trip ride status is not Null");
        }
        trip.setRideStatus(RideStatus.REQUESTED);
    }

    public void ride_in_progress(){
        if (trip.getRideStatus() != RideStatus.REQUESTED){
            throw new IllegalArgumentException("trip ride status is not REQUESTED");
        }
        trip.setRideStatus(RideStatus.IN_PROGRESS);
    }

    public PaymentReceipt complete_ride(){
        if (trip.getRideStatus() != RideStatus.IN_PROGRESS){
            throw new IllegalArgumentException("trip ride status is not IN_PROGRESS");
        }
        trip.setRideStatus(RideStatus.COMPLETED);
        Double fare = fareStrategy.calculateFare(trip, vehicleRateCard);
        PaymentReceipt receipt = payStrategy.pay(fare);
        return receipt;
    }
}

class UberDemo {
    public static void main(String[] args){
        Rider rider = new Rider(1, "Ravi");
        Driver driver = new Driver(1, "Prakash", VehicleType.FOUR_WHEELER, "DL9CAB0817");
        Location src = new Location(10);
        Location dest = new Location(25);

        Trip trip = new Trip(rider, driver, src, dest);

        TripService service = new TripService(trip, new DynamicFareStrategy(), new UPIPayStrategy());
        service.ride_requested();
        service.ride_in_progress();
        service.complete_ride();
    }
}
