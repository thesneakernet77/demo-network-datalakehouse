/**
 * Ticket Generation Service
 * Creates detailed field service tickets with hardware manual references
 * Used by AI agents and autonomous executor for crew dispatch
 */

import { hardwareManualService, TroubleshootingGuide, ManagementProcedure } from './hardwareManualService';
import { Alert, CellTower, KPIMetrics, TechnologyType } from '@/types';

export interface FieldServiceTicket {
  ticket_id: string;
  timestamp: Date;
  priority: 'critical' | 'high' | 'medium' | 'low';
  status: 'open' | 'assigned' | 'in_progress' | 'resolved' | 'closed';

  // Site Information
  tower_id: string;
  site_id: string;
  site_location: {
    city: string;
    region: string;
    latitude: number;
    longitude: number;
    elevation_m: number;
  };
  site_access: {
    type: string;
    accessibility: string;
    special_instructions?: string;
  };

  // Problem Description
  issue_summary: string;
  issue_details: string;
  affected_services: string[];
  user_impact: string;
  sla_tier: string;

  // Equipment Information
  equipment: {
    manufacturer: string;
    model: string;
    firmware_version: string;
    baseband_version: string;
    serial_number?: string;
    warranty_status?: string;
  };

  // Hardware Manual References
  manual_references: {
    manual_id: string;
    troubleshooting_guide?: TroubleshootingGuide;
    recommended_procedures: ManagementProcedure[];
    vendor_support_contact: {
      phone: string;
      email: string;
      portal: string;
    };
  };

  // Diagnostic Information
  diagnostics: {
    recent_kpis: string[];
    environmental_factors: string[];
    sensor_readings: string[];
    related_alerts: string[];
  };

  // Work Instructions
  work_instructions: {
    estimated_time: string;
    required_skills: string[];
    required_tools: string[];
    safety_warnings: string[];
    step_by_step_procedure: string[];
    verification_steps: string[];
    rollback_procedure?: string[];
  };

  // Assignment
  assigned_to?: string;
  assigned_at?: Date;
  estimated_arrival?: Date;

  // Resolution
  resolution_notes?: string;
  resolved_at?: Date;
  resolved_by?: string;
  parts_used?: string[];
  actual_time_spent?: string;
}

class TicketGenerationService {
  /**
   * Generate comprehensive field service ticket
   */
  generateTicket(
    alert: Alert,
    tower: CellTower,
    recentKPIs: KPIMetrics[],
    aiAnalysis?: {
      rootCause: string;
      recommendations: string[];
      requiresSiteVisit: boolean;
      requiresVendorSupport: boolean;
      estimatedResolutionTime?: string;
    }
  ): FieldServiceTicket {
    const manual = hardwareManualService.getManual(tower.manufacturer, tower.hardware_model);
    const troubleshootingGuide = hardwareManualService.getTroubleshootingGuide(
      tower.manufacturer,
      tower.hardware_model,
      alert.description
    );

    const ticket_id = `FST-${Date.now()}-${Math.floor(Math.random() * 1000)}`;
    const priority = this.determinePriority(alert, tower);

    const ticket: FieldServiceTicket = {
      ticket_id,
      timestamp: new Date(),
      priority,
      status: 'open',

      tower_id: tower.tower_id,
      site_id: tower.site_id,
      site_location: {
        city: tower.city,
        region: tower.region,
        latitude: tower.latitude,
        longitude: tower.longitude,
        elevation_m: tower.elevation_m,
      },
      site_access: {
        type: tower.site_access_type,
        accessibility: tower.site_accessibility,
        special_instructions: this.generateAccessInstructions(tower),
      },

      issue_summary: alert.description,
      issue_details: this.generateIssueDetails(alert, tower, aiAnalysis),
      affected_services: this.identifyAffectedServices(tower, alert),
      user_impact: this.calculateUserImpact(tower, alert),
      sla_tier: tower.sla_tier,

      equipment: {
        manufacturer: tower.manufacturer,
        model: tower.hardware_model,
        firmware_version: tower.firmware_version,
        baseband_version: tower.baseband_version,
        serial_number: `SN-${tower.tower_id.replace('TOWER-', '')}`,
        warranty_status: 'In Warranty', // Simplified
      },

      manual_references: {
        manual_id: manual?.manual_id || 'N/A',
        troubleshooting_guide: troubleshootingGuide ?? undefined,
        recommended_procedures: this.selectRelevantProcedures(manual, alert, troubleshootingGuide ?? undefined),
        vendor_support_contact: manual ? manual.support_contact : {
          phone: 'N/A',
          email: 'N/A',
          portal: 'N/A',
        },
      },

      diagnostics: {
        recent_kpis: this.formatKPIsForTicket(recentKPIs),
        environmental_factors: this.identifyEnvironmentalFactors(tower, alert),
        sensor_readings: [`Tower Status: ${tower.status}`, `Power Source: ${tower.power_source}`, `Backhaul: ${tower.backhaul_type}`],
        related_alerts: [alert.alert_id],
      },

      work_instructions: this.generateWorkInstructions(
        tower,
        alert,
        troubleshootingGuide ?? undefined,
        manual,
        aiAnalysis
      ),
    };

    return ticket;
  }

  /**
   * Generate ticket in plain text format for field technician
   */
  formatTicketForFieldTech(ticket: FieldServiceTicket): string {
    return `
═══════════════════════════════════════════════════════════════════
                    FIELD SERVICE TICKET
═══════════════════════════════════════════════════════════════════

TICKET: ${ticket.ticket_id}
PRIORITY: ${ticket.priority.toUpperCase()}
CREATED: ${ticket.timestamp.toISOString()}
SLA TIER: ${ticket.sla_tier}

───────────────────────────────────────────────────────────────────
SITE INFORMATION
───────────────────────────────────────────────────────────────────
Tower ID: ${ticket.tower_id}
Site ID: ${ticket.site_id}
Location: ${ticket.site_location.city}, ${ticket.site_location.region}
Coordinates: ${ticket.site_location.latitude.toFixed(4)}, ${ticket.site_location.longitude.toFixed(4)}
Elevation: ${ticket.site_location.elevation_m}m

Site Access: ${ticket.site_access.type} (${ticket.site_access.accessibility})
${ticket.site_access.special_instructions ? `Special Instructions: ${ticket.site_access.special_instructions}` : ''}

───────────────────────────────────────────────────────────────────
PROBLEM DESCRIPTION
───────────────────────────────────────────────────────────────────
${ticket.issue_summary}

${ticket.issue_details}

Affected Services: ${ticket.affected_services.join(', ')}
User Impact: ${ticket.user_impact}

───────────────────────────────────────────────────────────────────
EQUIPMENT INFORMATION
───────────────────────────────────────────────────────────────────
Manufacturer: ${ticket.equipment.manufacturer}
Model: ${ticket.equipment.model}
Firmware: ${ticket.equipment.firmware_version}
Baseband: ${ticket.equipment.baseband_version}
Serial Number: ${ticket.equipment.serial_number}
Warranty: ${ticket.equipment.warranty_status}

───────────────────────────────────────────────────────────────────
HARDWARE MANUAL REFERENCE
───────────────────────────────────────────────────────────────────
Manual ID: ${ticket.manual_references.manual_id}

${ticket.manual_references.troubleshooting_guide ? `
Known Issue: ${ticket.manual_references.troubleshooting_guide.symptom}
Issue ID: ${ticket.manual_references.troubleshooting_guide.issue_id}

Possible Causes:
${ticket.manual_references.troubleshooting_guide.possible_causes.map((c, i) => `  ${i + 1}. ${c}`).join('\n')}

Diagnostic Steps:
${ticket.manual_references.troubleshooting_guide.diagnostic_steps.map((s, i) => `  ${i + 1}. ${s}`).join('\n')}

Resolution Steps:
${ticket.manual_references.troubleshooting_guide.resolution_steps.map((s, i) => `  ${i + 1}. ${s}`).join('\n')}

Estimated Resolution Time: ${ticket.manual_references.troubleshooting_guide.estimated_resolution_time}
` : 'No specific troubleshooting guide found.'}

Vendor Support:
  Phone: ${ticket.manual_references.vendor_support_contact.phone}
  Email: ${ticket.manual_references.vendor_support_contact.email}
  Portal: ${ticket.manual_references.vendor_support_contact.portal}

───────────────────────────────────────────────────────────────────
WORK INSTRUCTIONS
───────────────────────────────────────────────────────────────────
Estimated Time: ${ticket.work_instructions.estimated_time}

Required Skills: ${ticket.work_instructions.required_skills.join(', ')}

Required Tools:
${ticket.work_instructions.required_tools.map((t, i) => `  ${i + 1}. ${t}`).join('\n')}

⚠️  SAFETY WARNINGS:
${ticket.work_instructions.safety_warnings.map((w, i) => `  ${i + 1}. ${w}`).join('\n')}

PROCEDURE:
${ticket.work_instructions.step_by_step_procedure.map((s, i) => `  ${i + 1}. ${s}`).join('\n')}

VERIFICATION:
${ticket.work_instructions.verification_steps.map((s, i) => `  ${i + 1}. ${s}`).join('\n')}

${ticket.work_instructions.rollback_procedure ? `
ROLLBACK (if needed):
${ticket.work_instructions.rollback_procedure.map((s, i) => `  ${i + 1}. ${s}`).join('\n')}
` : ''}

───────────────────────────────────────────────────────────────────
DIAGNOSTIC DATA
───────────────────────────────────────────────────────────────────
Recent KPIs:
${ticket.diagnostics.recent_kpis.map(k => `  • ${k}`).join('\n')}

Environmental Factors:
${ticket.diagnostics.environmental_factors.map(f => `  • ${f}`).join('\n')}

Sensor Readings:
${ticket.diagnostics.sensor_readings.map(s => `  • ${s}`).join('\n')}

───────────────────────────────────────────────────────────────────
RECOMMENDED PROCEDURES (from manual)
───────────────────────────────────────────────────────────────────
${ticket.manual_references.recommended_procedures.map(proc => `
${proc.name} (${proc.procedure_id})
  Category: ${proc.category}
  Estimated Time: ${proc.estimated_time}
  Access Level Required: ${proc.required_access_level}
`).join('\n')}

═══════════════════════════════════════════════════════════════════
                        END OF TICKET
═══════════════════════════════════════════════════════════════════
`;
  }

  private determinePriority(alert: Alert, tower: CellTower): 'critical' | 'high' | 'medium' | 'low' {
    if (alert.severity === 'critical' || tower.sla_tier === 'Critical') {
      return 'critical';
    } else if (alert.severity === 'warning' && tower.sla_tier === 'Standard') {
      return 'high';
    } else if (alert.severity === 'warning') {
      return 'medium';
    }
    return 'low';
  }

  private generateAccessInstructions(tower: CellTower): string | undefined {
    const instructions: string[] = [];

    if (tower.site_accessibility === 'Remote') {
      instructions.push('4WD vehicle required');
      instructions.push('Coordinate with local authorities if needed');
    }
    if (tower.site_accessibility === 'Difficult') {
      instructions.push('Special access equipment may be required');
    }
    if (tower.site_access_type === 'Rooftop') {
      instructions.push('Fall protection equipment mandatory');
    }
    if (tower.climate_zone === 'Polar' || tower.climate_zone === 'Continental') {
      instructions.push('Cold weather gear required');
    }
    if (tower.climate_zone === 'Tropical') {
      instructions.push('Extreme heat precautions');
    }

    return instructions.length > 0 ? instructions.join('; ') : undefined;
  }

  private generateIssueDetails(alert: Alert, _tower: CellTower, aiAnalysis?: any): string {
    let details = `Alert Type: ${alert.alert_type}\n`;
    details += `Severity: ${alert.severity}\n`;
    details += `Time Reported: ${alert.timestamp.toISOString()}\n\n`;

    if (aiAnalysis) {
      details += `AI Root Cause Analysis: ${aiAnalysis.rootCause}\n\n`;
      details += `AI Recommendations:\n${aiAnalysis.recommendations.map((r: string, i: number) => `  ${i + 1}. ${r}`).join('\n')}`;
    }

    return details;
  }

  private identifyAffectedServices(tower: CellTower, alert: Alert): string[] {
    const services = [];
    if (tower.technology.includes(TechnologyType.FIVE_G)) services.push('5G Service');
    if (tower.technology.includes(TechnologyType.FOUR_G)) services.push('4G LTE Service');
    if (tower.technology.includes(TechnologyType.THREE_G)) services.push('3G Service');
    if (alert.alert_type === 'cell_outage') services.push('Voice Calls', 'Data Services', 'SMS');
    return services;
  }

  private calculateUserImpact(tower: CellTower, alert: Alert): string {
    if (alert.severity === 'critical') {
      return `HIGH - Up to ${tower.capacity} users affected in ${tower.coverage_radius_km} km radius`;
    } else if (alert.severity === 'warning') {
      return `MEDIUM - Degraded service for approximately ${Math.floor(tower.capacity * 0.3)} users`;
    }
    return 'LOW - Minimal user impact';
  }

  private selectRelevantProcedures(manual: any, alert: Alert, _troubleshootingGuide?: TroubleshootingGuide): ManagementProcedure[] {
    if (!manual) return [];

    // Select procedures based on alert type and troubleshooting guide
    const procedures: ManagementProcedure[] = [];

    if (alert.alert_type === 'cell_outage') {
      procedures.push(...manual.management_procedures.filter((p: ManagementProcedure) =>
        p.category === 'troubleshooting' || p.name.includes('Reboot')
      ));
    } else if (alert.alert_type === 'degraded_service') {
      procedures.push(...manual.management_procedures.filter((p: ManagementProcedure) =>
        p.category === 'configuration' || p.category === 'monitoring'
      ));
    } else if (alert.alert_type === 'equipment_failure') {
      procedures.push(...manual.management_procedures.filter((p: ManagementProcedure) =>
        p.category === 'troubleshooting' || p.category === 'maintenance'
      ));
    }

    return procedures.slice(0, 3); // Limit to top 3 relevant procedures
  }

  private formatKPIsForTicket(kpis: KPIMetrics[]): string[] {
    if (kpis.length === 0) return ['No recent KPIs available'];

    const latest = kpis[kpis.length - 1];
    return [
      `Call Setup Success Rate: ${latest.call_setup_success_rate.toFixed(1)}%`,
      `Call Drop Rate: ${latest.call_drop_rate.toFixed(2)}%`,
      `Handover Success Rate: ${latest.handover_success_rate.toFixed(1)}%`,
      `Average Latency: ${latest.avg_latency.toFixed(1)} ms`,
      `Packet Loss: ${latest.packet_loss_rate.toFixed(2)}%`,
      `Active Users: ${latest.active_users}`,
      `CPU Utilization: ${latest.cpu_utilization.toFixed(1)}%`,
      `Temperature: ${latest.temperature.toFixed(1)}°C`,
    ];
  }

  private identifyEnvironmentalFactors(tower: CellTower, alert: Alert): string[] {
    const factors = [];
    factors.push(`Climate Zone: ${tower.climate_zone}`);
    factors.push(`Terrain: ${tower.terrain_type}`);
    if (alert.alert_type === 'equipment_failure') {
      factors.push('Check for water ingress, overheating, or physical damage');
    }
    if (tower.power_source !== 'Grid') {
      factors.push(`Alternative power source (${tower.power_source}) - check status`);
    }
    return factors;
  }

  private generateWorkInstructions(
    _tower: CellTower,
    alert: Alert,
    troubleshootingGuide?: TroubleshootingGuide,
    manual?: any,
    aiAnalysis?: any
  ): FieldServiceTicket['work_instructions'] {
    return {
      estimated_time: troubleshootingGuide?.estimated_resolution_time || aiAnalysis?.estimatedResolutionTime || '1-4 hours',
      required_skills: ['RF Technician', 'Network Engineer', troubleshootingGuide?.requires_vendor_support ? 'Vendor Certified' : ''].filter(Boolean),
      required_tools: troubleshootingGuide?.diagnostic_steps
        ? ['Multimeter', 'Spectrum Analyzer', 'Laptop with configuration tools', 'Safety equipment']
        : ['Standard toolkit', 'Laptop with console cable', 'Test UE'],
      safety_warnings: manual?.safety.warnings || [
        'RF RADIATION HAZARD: Maintain safe distance from active antennas',
        'HIGH VOLTAGE: Follow lockout/tagout procedures',
        'FALL HAZARD: Use proper fall protection at heights',
      ],
      step_by_step_procedure: this.buildProcedure(alert, troubleshootingGuide, aiAnalysis),
      verification_steps: [
        'Verify tower status is HEALTHY in EMS',
        'Check all KPIs return to normal thresholds',
        'Test UE attachment and data session',
        'Confirm no critical alarms',
        'Update ticket with resolution notes',
      ],
      rollback_procedure: troubleshootingGuide?.diagnostic_steps.length ?
        ['Document current state', 'Restore previous configuration if available', 'Contact NOC for remote assistance'] :
        undefined,
    };
  }

  private buildProcedure(alert: Alert, troubleshootingGuide?: TroubleshootingGuide, aiAnalysis?: any): string[] {
    if (troubleshootingGuide) {
      return [
        ...troubleshootingGuide.diagnostic_steps.map(s => `[DIAGNOSTIC] ${s}`),
        ...troubleshootingGuide.resolution_steps.map(s => `[RESOLUTION] ${s}`),
      ];
    }

    if (aiAnalysis?.recommendations) {
      return aiAnalysis.recommendations.map((r: string) => `[AI RECOMMENDATION] ${r}`);
    }

    // Generic procedure based on alert type
    const procedures: Record<string, string[]> = {
      cell_outage: [
        'Check power supply and battery backup',
        'Verify backhaul connectivity',
        'Check for alarms in EMS',
        'Perform soft reboot if no hardware issues found',
        'Escalate to vendor if problem persists',
      ],
      degraded_service: [
        'Check RF interference levels',
        'Verify antenna alignment',
        'Check backhaul utilization',
        'Review recent configuration changes',
        'Optimize RF parameters if needed',
      ],
      equipment_failure: [
        'Visual inspection of equipment',
        'Check for overheating or physical damage',
        'Review equipment logs',
        'Replace faulty component if identified',
        'Contact vendor for RMA if needed',
      ],
    };

    return procedures[alert.alert_type] || [
      'Perform site inspection',
      'Review diagnostic data',
      'Follow troubleshooting guide',
      'Document findings',
      'Implement fix or escalate',
    ];
  }
}

// Export singleton instance
export const ticketGenerationService = new TicketGenerationService();
