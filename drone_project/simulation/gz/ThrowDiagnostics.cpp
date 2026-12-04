#include <gz/sim/System.hh>
#include <gz/sim/Model.hh>
#include <gz/sim/Link.hh>
#include <gz/sim/Joint.hh>
#include <gz/sim/Util.hh>
#include <gz/plugin/Register.hh>
#include <gz/transport/Node.hh>
#include <gz/msgs/double_v.pb.h>
#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <limits>

// Observation components only. No pose/velocity commands, forces or controllers.
class ThrowDiagnostics : public gz::sim::System, public gz::sim::ISystemConfigure,
  public gz::sim::ISystemPostUpdate
{
public:
  void Configure(const gz::sim::Entity & entity, const std::shared_ptr<const sdf::Element> &,
    gz::sim::EntityComponentManager & ecm, gz::sim::EventManager &) override
  {
    model_ = gz::sim::Model(entity);
    base_ = gz::sim::Link(model_.LinkByName(ecm, "base_link"));
    base_.EnableVelocityChecks(ecm);
    for (size_t i = 0; i < joints_.size(); ++i) {
      joints_[i] = gz::sim::Joint(model_.JointByName(ecm, "rotor_" + std::to_string(i) + "_joint"));
      joints_[i].EnableVelocityCheck(ecm);
    }
    pub_ = node_.Advertise<gz::msgs::Double_V>("/phase2c/diagnostics");
  }

  void PostUpdate(const gz::sim::UpdateInfo & info, const gz::sim::EntityComponentManager & ecm) override
  {
    if (info.paused || info.simTime - last_ < std::chrono::milliseconds(20)) {return;}
    last_ = info.simTime;
    const auto pose = gz::sim::worldPose(model_.Entity(), ecm);
    const auto q = pose.Rot();
    const double nan = std::numeric_limits<double>::quiet_NaN();
    const auto velocity = base_.WorldLinearVelocity(ecm);
    const auto angular = base_.WorldAngularVelocity(ecm);
    gz::msgs::Double_V record;
    for (double v : {std::chrono::duration<double>(info.simTime).count(), pose.Pos().Z(),
      std::acos(std::clamp(1.0-2.0*(q.X()*q.X()+q.Y()*q.Y()), -1.0, 1.0))})
    {record.add_data(v);}
    for (const auto & vector : {velocity, angular}) {
      for (size_t i = 0; i < 3; ++i) {record.add_data(vector ? (*vector)[i] : nan);}
    }
    for (const auto & joint : joints_) {
      const auto speed = joint.Velocity(ecm);
      record.add_data(speed && !speed->empty() ? speed->front() : nan);
    }
    for (double value : {q.W(), q.X(), q.Y(), q.Z()}) {record.add_data(value);}
    pub_.Publish(record);
  }

private:
  gz::sim::Model model_;
  gz::sim::Link base_;
  std::array<gz::sim::Joint,4> joints_;
  gz::transport::Node node_;
  gz::transport::Node::Publisher pub_;
  std::chrono::steady_clock::duration last_{};
};
GZ_ADD_PLUGIN(ThrowDiagnostics, gz::sim::System, ThrowDiagnostics::ISystemConfigure,
  ThrowDiagnostics::ISystemPostUpdate)
