import { Routes, Route } from 'react-router-dom';
import Navbar from './components/Navbar';
import ProtectedRoute from './components/ProtectedRoute';
import Search from './pages/Search';
import Login from './pages/Login';
import Register from './pages/Register';
import OAuthCallback from './pages/OAuthCallback';
import HotelDetail from './pages/HotelDetail';
import MyBookings from './pages/MyBookings';
import ManageBookings from './pages/ManageBookings';
import StaffHome from './pages/StaffHome';
import RevenueDashboard from './pages/RevenueDashboard';
import OccupancyDashboard from './pages/OccupancyDashboard';
import BookingTrends from './pages/BookingTrends';
import CancellationAnalysis from './pages/CancellationAnalysis';
import MLPredictions from './pages/MLPredictions';
import PricingSuggestions from './pages/PricingSuggestions';
import GuestSegments from './pages/GuestSegments';
import AIAssistant from './pages/AIAssistant';
import AIReports from './pages/AIReports';
import UploadDataset from './pages/UploadDataset';
import Reports from './pages/Reports';
import StaffAccess from './pages/StaffAccess';

export default function App() {
  return (
    <div className="app">
      <Navbar />
      <main className="container">
        <Routes>
          <Route path="/" element={<Search />} />
          <Route path="/login" element={<Login />} />
          <Route path="/register" element={<Register />} />
          <Route path="/oauth/callback" element={<OAuthCallback />} />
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
            path="/staff/access"
            element={
              <ProtectedRoute roles={['admin']}>
                <StaffAccess />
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
          <Route
            path="/staff/ml-predictions"
            element={<ProtectedRoute roles={['staff', 'admin']}><MLPredictions /></ProtectedRoute>}
          />
          <Route
            path="/staff/pricing-suggestions"
            element={<ProtectedRoute roles={['staff', 'admin']}><PricingSuggestions /></ProtectedRoute>}
          />
          <Route
            path="/staff/guest-segments"
            element={<ProtectedRoute roles={['staff', 'admin']}><GuestSegments /></ProtectedRoute>}
          />
          <Route
            path="/assistant"
            element={<ProtectedRoute roles={['customer', 'staff', 'admin']}><AIAssistant /></ProtectedRoute>}
          />
          <Route
            path="/staff/ai-reports"
            element={<ProtectedRoute roles={['staff', 'admin']}><AIReports /></ProtectedRoute>}
          />
          <Route
            path="/staff/upload-dataset"
            element={<ProtectedRoute roles={['staff', 'admin']}><UploadDataset /></ProtectedRoute>}
          />
          <Route
            path="/staff/reports"
            element={<ProtectedRoute roles={['staff', 'admin']}><Reports /></ProtectedRoute>}
          />
        </Routes>
      </main>
    </div>
  );
}
