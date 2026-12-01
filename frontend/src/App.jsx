import { Routes, Route } from 'react-router-dom';
import Navbar from './components/Navbar';
import ProtectedRoute from './components/ProtectedRoute';
import Search from './pages/Search';
import Login from './pages/Login';
import Register from './pages/Register';
import HotelDetail from './pages/HotelDetail';
import MyBookings from './pages/MyBookings';
import ManageBookings from './pages/ManageBookings';
import StaffHome from './pages/StaffHome';
import RevenueDashboard from './pages/RevenueDashboard';
import OccupancyDashboard from './pages/OccupancyDashboard';
import BookingTrends from './pages/BookingTrends';
import CancellationAnalysis from './pages/CancellationAnalysis';

export default function App() {
  return (
    <div className="app">
      <Navbar />
      <main className="container">
        <Routes>
          <Route path="/" element={<Search />} />
          <Route path="/login" element={<Login />} />
          <Route path="/register" element={<Register />} />
          <Route path="/hotels/:id" element={<HotelDetail />} />
          <Route
            path="/my-bookings"
            element={
              <ProtectedRoute roles={['customer']}>
                <MyBookings />
              </ProtectedRoute>
            }
          />
          <Route
            path="/staff"
            element={
              <ProtectedRoute roles={['staff', 'admin']}>
                <StaffHome />
              </ProtectedRoute>
            }
          />
          <Route
            path="/staff/bookings"
            element={
              <ProtectedRoute roles={['staff', 'admin']}>
                <ManageBookings />
              </ProtectedRoute>
            }
          />
          <Route
            path="/staff/revenue"
            element={
              <ProtectedRoute roles={['staff', 'admin']}>
                <RevenueDashboard />
              </ProtectedRoute>
            }
          />
          <Route
            path="/staff/occupancy"
            element={
              <ProtectedRoute roles={['staff', 'admin']}>
                <OccupancyDashboard />
              </ProtectedRoute>
            }
          />
          <Route
            path="/staff/trends"
            element={
              <ProtectedRoute roles={['staff', 'admin']}>
                <BookingTrends />
              </ProtectedRoute>
            }
          />
          <Route
            path="/staff/cancellations"
            element={
              <ProtectedRoute roles={['staff', 'admin']}>
                <CancellationAnalysis />
              </ProtectedRoute>
            }
          />
        </Routes>
      </main>
    </div>
  );
}
