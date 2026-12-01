const User = require('../models/User');
const generateToken = require('../utils/generateToken');

// POST /api/auth/register
async function register(req, res) {
  try {
    const { name, email, password, role } = req.body;
    if (!name || !email || !password) {
      return res.status(400).json({ message: 'name, email and password are required' });
    }
    const existing = await User.findOne({ email: email.toLowerCase() });
    if (existing) return res.status(409).json({ message: 'Email already registered' });

    const user = await User.create({
      name,
      email,
      password,
      role: role === 'staff' ? 'staff' : 'customer', // admin cannot self-assign via public register
    });

    res.status(201).json({
      user: { id: user._id, name: user.name, email: user.email, role: user.role, hotel: user.hotel },
      token: generateToken(user),
    });
  } catch (err) {
    // Handle Mongoose validation errors gracefully (e.g., password < 6 chars)
    if (err.name === 'ValidationError') {
      return res.status(400).json({ message: err.message });
    }
    // Handle duplicate key error if unique index trips
    if (err.code === 11000) {
      return res.status(409).json({ message: 'Email already registered' });
    }
    res.status(500).json({ message: err.message });
  }
}

// POST /api/auth/login
async function login(req, res) {
  try {
    const { email, password } = req.body;
    const user = await User.findOne({ email: (email || '').toLowerCase() });
    if (!user || !(await user.comparePassword(password))) {
      return res.status(401).json({ message: 'Invalid email or password' });
    }
    res.json({
      user: { id: user._id, name: user.name, email: user.email, role: user.role, hotel: user.hotel },
      token: generateToken(user),
    });
  } catch (err) {
    res.status(500).json({ message: err.message });
  }
}

// GET /api/auth/me
async function me(req, res) {
  res.json({ user: req.user });
}

module.exports = { register, login, me };