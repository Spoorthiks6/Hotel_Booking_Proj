import { createContext, useContext, useState, useEffect, useCallback } from 'react';
import api from '../api/axios';

const AuthContext = createContext(null);

export const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [hotels, setHotels] = useState([]);
  const [hotelsLoading, setHotelsLoading] = useState(false);
  const [hotelsError, setHotelsError] = useState('');

  const completeOAuthLogin = useCallback(async (token) => {
    localStorage.setItem('token', token);
    try {
      const response = await api.get('/auth/me');
      const userData = response.data.user;
      localStorage.setItem('userInfo', JSON.stringify(userData));
      setUser(userData);
      return userData;
    } catch (error) {
      localStorage.removeItem('token');
      localStorage.removeItem('userInfo');
      setUser(null);
      throw error;
    }
  }, []);

  // Check for existing session on initial load
  useEffect(() => {
    const storedUser = localStorage.getItem('userInfo');
    const token = localStorage.getItem('token');
    
    if (storedUser && token) {
      try {
        setUser(JSON.parse(storedUser));
      } catch (err) {
        console.error('Failed to parse stored user', err);
        localStorage.removeItem('userInfo');
        localStorage.removeItem('token');
      }
    }
    setLoading(false);
  }, []);

  useEffect(() => {
    if (loading) return undefined;
    if (!user || !['staff', 'admin', 'head_admin'].includes(user.role)) {
      setHotels([]);
      setHotelsLoading(false);
      setHotelsError('');
      localStorage.removeItem('selectedHotelId');
      return undefined;
    }

    let active = true;
    setHotels([]);
    setHotelsLoading(true);
    setHotelsError('');
    api.get('/users/hotels')
      .then(({ data }) => {
        if (!active) return;
        const availableHotels = Array.isArray(data) ? data : [];
        const preferredId = localStorage.getItem('selectedHotelId');
        const selectedHotel = availableHotels.find((hotel) => hotel._id === preferredId)
          || availableHotels.find((hotel) => hotel._id === user.hotel)
          || availableHotels[0];
        const updatedUser = { ...user, hotel: selectedHotel?._id || null };

        setHotels(availableHotels);
        setUser(updatedUser);
        localStorage.setItem('userInfo', JSON.stringify(updatedUser));
        if (selectedHotel) {
          localStorage.setItem('selectedHotelId', selectedHotel._id);
        } else {
          localStorage.removeItem('selectedHotelId');
        }
      })
      .catch((error) => {
        if (!active) return;
        setHotels([]);
        setHotelsError(error.response?.data?.detail || 'Could not load your hotels. Refresh and try again.');
      })
      .finally(() => {
        if (active) setHotelsLoading(false);
      });

    return () => {
      active = false;
    };
  }, [loading, user?.id, user?._id, user?.email, user?.role]);

  const selectHotel = useCallback((hotelId) => {
    const selectedHotel = hotels.find((hotel) => hotel._id === hotelId);
    if (!selectedHotel) return;

    localStorage.setItem('selectedHotelId', selectedHotel._id);
    setUser((currentUser) => {
      if (!currentUser) return currentUser;
      const updatedUser = { ...currentUser, hotel: selectedHotel._id };
      localStorage.setItem('userInfo', JSON.stringify(updatedUser));
      return updatedUser;
    });
  }, [hotels]);

  // Login function
  const login = async (email, password) => {
    try {
      const response = await api.post('/auth/login', { email, password });
      
      const { token, user: userData } = response.data;

      // Save token and user details to localStorage
      localStorage.setItem('token', token);
      localStorage.setItem('userInfo', JSON.stringify(userData));

      // Update state so Navbar and routes update immediately
      setUser(userData);

      return { success: true, user: userData };
    } catch (error) {
      console.error('Login error:', error);
      return {
        success: false,
        message: error.response?.data?.detail || error.response?.data?.message || 'Login failed. Please check your credentials.'
      };
    }
  };

  // Register function
  const register = async (name, email, password) => {
    try {
      const response = await api.post('/auth/register', { name, email, password });
      const { token, user: userData } = response.data;

      // Save token and user details to localStorage
      localStorage.setItem('token', token);
      localStorage.setItem('userInfo', JSON.stringify(userData));

      // Update state so user is logged in instantly after registration
      setUser(userData);

      return { success: true, user: userData };
    } catch (error) {
      console.error('Registration error:', error);
      // Re-throw so your Register.jsx component can capture error.response.data.message
      throw error;
    }
  };

  // Logout function
  const logout = () => {
    localStorage.removeItem('token');
    localStorage.removeItem('userInfo');
    localStorage.removeItem('selectedHotelId');
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{
      user,
      login,
      register,
      logout,
      loading,
      completeOAuthLogin,
      hotels,
      hotelsLoading,
      hotelsError,
      selectHotel,
    }}>
      {!loading && children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};