require('dotenv').config();
const mongoose = require('mongoose');
const connectDB = require('./config/db');
const User = require('./models/User');
const Hotel = require('./models/Hotel');
const Room = require('./models/Room');

async function seed() {
  await connectDB();

  // Clear existing data safely
  await Promise.all([
    User.deleteMany({ role: { $in: ['staff', 'customer'] } }),
    Hotel.deleteMany({}),
    Room.deleteMany({}),
  ]);

  // 1. Create Demo Customer (Plain text password, handled by model pre-save hook)
  const customer = await User.create({
    name: 'Demo Customer',
    email: 'customer@demo.com',
    password: 'password123',
    role: 'customer',
  });

  // 2. Define Hotels Data with distinct details & unique images
  const hotelsData = [
    {
      name: 'Grand Palace Hotel',
      description: 'A comfortable luxury hotel in the heart of the city with stunning views.',
      location: { city: 'Bengaluru', country: 'India', address: 'MG Road' },
      amenities: ['Free WiFi', 'Pool', 'Breakfast included', 'Gym'],
      images: [
        'https://images.unsplash.com/photo-1566073771259-6a8506099945?auto=format&fit=crop&w=1400&q=85',
        'https://images.unsplash.com/photo-1551882547-ff40c63fe5fa?auto=format&fit=crop&w=1400&q=85',
        'https://images.unsplash.com/photo-1564501049412-61c2a3083791?auto=format&fit=crop&w=1400&q=85'
      ],
      staffDetails: { name: 'Grand Palace Staff', email: 'staff.grandpalace@demo.com' }
    },
    {
      name: 'Seaside Luxury Resort',
      description: 'Beachfront paradise offering direct ocean access and world-class relaxation.',
      location: { city: 'Goa', country: 'India', address: 'Calangute Beach' },
      amenities: ['Free WiFi', 'Beach Access', 'Pool', 'Bar', 'AC'],
      images: [
        'https://images.unsplash.com/photo-1582719508461-905c673771fd?auto=format&fit=crop&w=1400&q=85',
        'https://images.unsplash.com/photo-1540541338287-41700207dee6?auto=format&fit=crop&w=1400&q=85',
        'https://images.unsplash.com/photo-1564501049412-61c2a3083791?auto=format&fit=crop&w=1400&q=85'
      ],
      staffDetails: { name: 'Seaside Staff', email: 'staff.seaside@demo.com' }
    },
    {
      name: 'Alpine Peak Lodge',
      description: 'Cozy mountain lodge perfect for scenic views and peaceful retreats.',
      location: { city: 'Manali', country: 'India', address: 'Mall Road' },
      amenities: ['Free WiFi', 'Fireplace', 'Parking', 'Mountain View'],
      images: [
        'https://images.unsplash.com/photo-1542314831-068cd1dbfeeb?auto=format&fit=crop&w=1400&q=85',
        'https://images.unsplash.com/photo-1505691938895-1758d7feb511?auto=format&fit=crop&w=1400&q=85',
        'https://images.unsplash.com/photo-1445019980597-93fa8acb246c?auto=format&fit=crop&w=1400&q=85'
      ],
      staffDetails: { name: 'Alpine Staff', email: 'staff.alpine@demo.com' }
    },
    {
      name: 'Tokyo Metro Stay',
      description: 'Modern minimalist hotel located right in the vibrant heart of the capital.',
      location: { city: 'Tokyo', country: 'Japan', address: 'Shibuya Crossing' },
      amenities: ['Free WiFi', 'AC', 'Workspace', 'Breakfast Included'],
      images: [
        'https://images.unsplash.com/photo-1590490360182-c33d57733427?auto=format&fit=crop&w=1400&q=85',
        'https://images.unsplash.com/photo-1540518614846-7eded433c457?auto=format&fit=crop&w=1400&q=85',
        'https://images.unsplash.com/photo-1566665797739-1674de7a421a?auto=format&fit=crop&w=1400&q=85'
      ],
      staffDetails: { name: 'Tokyo Staff', email: 'staff.tokyo@demo.com' }
    }
  ];

  const roomsData = [];

  // 3. Loop through hotels to create them, assign unique staff, and populate rooms
  for (const data of hotelsData) {
    // Create staff member with plain text password
    const staff = await User.create({
      name: data.staffDetails.name,
      email: data.staffDetails.email,
      password: 'password123',
      role: 'staff',
    });

    // Create the hotel with the staff member as owner
    const hotel = await Hotel.create({
      name: data.name,
      description: data.description,
      location: data.location,
      amenities: data.amenities,
      images: data.images,
      owner: staff._id,
    });

    // Link hotel back to staff profile
    staff.hotel = hotel._id;
    await staff.save();

    // Generate rooms for this specific hotel
    roomsData.push(
      { hotel: hotel._id, roomNumber: '101', type: 'double', basePrice: 2000, capacity: 2, images: [data.images[0], data.images[1]] },
      { hotel: hotel._id, roomNumber: '102', type: 'single', basePrice: 1200, capacity: 1, images: [data.images[1], data.images[2]] },
      { hotel: hotel._id, roomNumber: '201', type: 'deluxe', basePrice: 3500, capacity: 3, images: [data.images[2], data.images[0]] },
      { hotel: hotel._id, roomNumber: '301', type: 'suite', basePrice: 6000, capacity: 4, images: [data.images[0], data.images[2]] }
    );
  }

  await Room.insertMany(roomsData);

  console.log('Seed complete! 4 hotels, rooms, and individual staff accounts successfully created.');
  console.log('--- Staff Logins (Password: password123) ---');
  console.log('1. Grand Palace -> staff.grandpalace@demo.com');
  console.log('2. Seaside     -> staff.seaside@demo.com');
  console.log('3. Alpine      -> staff.alpine@demo.com');
  console.log('4. Tokyo       -> staff.tokyo@demo.com');
  console.log('--- Customer Login ---');
  console.log('Customer       -> customer@demo.com / password123');

  await mongoose.disconnect();
}

seed().catch((err) => {
  console.error(err);
  process.exit(1);
});